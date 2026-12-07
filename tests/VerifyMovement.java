import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;
import org.nlogo.headless.HeadlessWorkspace;

/** Real-engine checks for prey sensing, stochastic pursuit and the legacy RNG stream. */
public class VerifyMovement {
    static HeadlessWorkspace world;
    static boolean classic;
    static void check(String expression, String message) throws Exception {
        if (!Boolean.TRUE.equals(world.report(expression))) throw new AssertionError(message);
    }
    static String state() throws Exception {
        return world.report("population-history") + "\n" + world.report(
            "map [a -> (list [who] of a [xcor] of a [ycor] of a [shape] of a [color] of a)] sort turtles")
            + "\n" + world.report("random-float 1");
    }
    static String digest() throws Exception {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(state().getBytes(StandardCharsets.UTF_8)));
    }
    static String smallSetup(boolean kill) {
        return "set initial-layout \"random\" set auto-world-size? false set world-side 31 "
            + (classic ? "set initial-rocks 3 set initial-papers 3 set initial-scissors 3 " : "set agents-per-species 3 ")
            + "set seed 24680 set max-steps 180 set show-log? false set save-history? true set kill-? " + kill + " setup";
    }
    static String create(int species, String label, int x, int y) {
        String command = classic ? new String[]{"create-rocks", "create-scissors", "create-papers"}[species]
            : "create-turtles";
        return command + " 1 [" + (classic ? "" : "set species-id " + (species == 2 ? "length species-names - 1" : species) + " apply-appearance ")
            + "set label \"" + label + "\" setxy " + x + " " + y + "] ";
    }
    public static void main(String[] args) throws Exception {
        int exit=0;
        try {
            Path model=Path.of(args[0]).toAbsolutePath();
            String variant=model.getFileName().toString().contains("-15") ? "rps15" :
                model.getFileName().toString().contains("lizard") ? "rpsls" : "classic";
            classic=variant.equals("classic");
            world=HeadlessWorkspace.newInstance(); world.open(model.toString());
            // Golden hashes were captured with the original model, before movement changes.
            int goldenCases=0;
            for(String line: Files.readAllLines(Path.of(args.length>1 ? args[1] : "tests/random-movement-golden.tsv"))) {
                if(!line.startsWith(variant+"\t")) continue;
                goldenCases++;
                String[] row=line.split("\t");
                world.command("set movement-mode \"random\" set seed 271828 set max-steps 180 set show-log? false"
                    + " set save-history? true set auto-world-size? true set initial-layout \""+row[1]+"\" set kill-? "+row[2]
                    + " setup repeat 180 [go-for-horizon]");
                if(!digest().equals(row[3])) throw new AssertionError("Legacy trajectory/RNG changed: "+line);
            }
            if(goldenCases != 4) throw new AssertionError("Expected four legacy golden cases");
            for(boolean kill: new boolean[]{true,false}) {
                world.command("set movement-mode \"random\" set attraction-strength 2 " + smallSetup(kill)
                    + " repeat 180 [go-for-horizon]");
                String random=state();
                world.command("set movement-mode \"hunt-prey\" set attraction-strength 0 " + smallSetup(kill)
                    + " repeat 180 [go-for-horizon]");
                if(!state().equals(random)) throw new AssertionError("Strength zero must preserve the exact random RNG stream");
            }
            world.command("set movement-mode \"hunt-prey\" set vision-radius 2 set attraction-strength 2 "
                +smallSetup(false)+" clear-turtles "
                +create(0,"hunter",0,0)+create(1,"wrapped",30,0)+create(1,"farther",3,0)
                +create(2,"predator",0,1)+create(0,"same",1,0));
            check("[nearest-prey] of one-of turtles with [label = \"hunter\"] = one-of turtles with [label = \"wrapped\"]",
                "Nearest edible target must use wrapped distance and ignore predators/conspecifics");
            world.command("set vision-radius-used 0");
            check("[nearest-prey] of one-of turtles with [label = \"hunter\"] = one-of turtles with [label = \"wrapped\"]",
                "Global vision must use the same periodic distance");
            world.command("set vision-radius-used 0.5");
            check("[nearest-prey] of one-of turtles with [label = \"hunter\"] = nobody", "Finite vision must exclude distant prey");
            world.command("repeat 100 [ask turtles [if not member? hunting-destination sort neighbors [error \"Invalid fallback step\"]]]");
            world.command("clear-turtles "+create(0,"hunter",10,10)+create(1,"prey",15,10)
                +"set vision-radius-used 0 set attraction-used 2");
            world.command("ask turtles with [label = \"hunter\"] ["
                +"let sites sort neighbors let weights prey-step-weights one-of turtles with [label = \"prey\"] "
                +"if length weights != 8 or min weights <= 0 [error \"All eight directions must retain positive probability\"] "
                +"if item (position (patch-at 1 0) sites) weights != max weights [error \"Bias must point toward prey\"] "
                +"let ratio (item (position (patch-at 1 0) sites) weights) / (item (position (patch-at -1 0) sites) weights) "
                +"if abs (ratio - exp 4) > 0.000001 [error \"Incorrect distance bias\"] "
                +"let approached 0 repeat 2000 [if [pxcor] of hunting-destination = 11 [set approached approached + 1]] "
                +"if approached < 1300 [error \"Sampled motion fails to favor the prey\"]]");
            String positions=world.report("map [a -> (list [who] of a [xcor] of a [ycor] of a)] sort turtles").toString();
            world.command("plan-prey-moves");
            if(!positions.equals(world.report("map [a -> (list [who] of a [xcor] of a [ycor] of a)] sort turtles").toString()))
                throw new AssertionError("Planning must not move agents before other decisions");
            check("all? turtles [member? planned-site sort neighbors]", "Every planned move is exactly one lattice step");
            // Close pairs must still encounter one another; no deterministic chase lock.
            world.command("clear-turtles "+create(0,"hunter",10,10)+create(1,"prey",11,10)
                +"set kill-used? false set total-encounters 0 repeat 100 [move-agents resolve-encounters]");
            check("step-conversions > 0 and count turtles = 2", "Soft pursuit must permit encounters and preserve conversion counts");
            for(boolean kill: new boolean[]{true,false}) {
                world.command("set movement-mode \"hunt-prey\" set attraction-strength 2 set vision-radius 20 " + smallSetup(kill)
                    +" repeat 180 [go-for-horizon if total-population != sum initial-counts - total-deaths [error \"Population balance\"]"
                    +" if not kill-used? and total-deaths != 0 [error \"Conversion deaths\"]"
                    +" if kill-used? and total-conversions != 0 [error \"Unexpected conversion\"]]");
                check("ticks = 180 and length population-history = 181", "Complete history and horizon in hunting mode");
                String hunting=state();
                check("actual-movement-mode = \"hunt-prey\" and vision-radius-used = 20 and attraction-used = 2", "Frozen movement settings");
                check("member? (list \"movement_mode\" \"hunt-prey\") initial-config and member? (list \"vision_radius_patches\" 20) initial-config", "Movement metadata captured");
                world.command("setup");
                String config=world.report("initial-config").toString();
                world.command("set movement-mode \"random\" set vision-radius 0 set attraction-strength 5 repeat 180 [go-for-horizon]");
                if(!hunting.equals(state()) || !config.equals(world.report("initial-config").toString()))
                    throw new AssertionError("Widget edits during a run must not change behavior or frozen configuration");
            }
            if(args.length > 2) {
                Path output=Path.of(args[2]).toAbsolutePath(); Files.createDirectories(output);
                world.command("export-results \""+output.resolve(variant)+"\"");
            }
            for(String invalid: new String[]{"set vision-radius -1", "set attraction-strength 6"}) {
                world.command("set vision-radius 20 set attraction-strength 2 "+invalid);
                boolean rejected=false;
                try {world.command("setup");} catch(Exception expected) {rejected=true;}
                if(!rejected) throw new AssertionError("Invalid movement configuration accepted");
            }
            System.out.println("PASS "+variant+": legacy hashes/RNG, zero-strength equivalence, wrapped/local/global prey sensing, soft attraction, synchronous planning, encounters, conservation, metadata and seed replay");
        } catch(Throwable error) {error.printStackTrace();exit=1;}
        finally {if(world!=null)world.dispose();}
        System.exit(exit);
    }
}
