import java.nio.file.Files;
import java.nio.file.Path;
import org.nlogo.headless.HeadlessWorkspace;
import org.nlogo.core.LogoList;

/** Exercise the shared engine in NetLogo itself, for both extended rulesets. */
public class VerifyExtended {
    static HeadlessWorkspace world;
    static void check(String expression, String message) throws Exception {
        if (!Boolean.TRUE.equals(world.report(expression))) throw new AssertionError(message);
    }
    public static void main(String[] args) throws Exception {
        int exit=0;
        try {
            world=HeadlessWorkspace.newInstance();
            world.open(Path.of(args[0]).toAbsolutePath().toString());
            world.command("set show-log? false setup");
            check("format-run-timestamp \"11:27:28.786 p. m. 06-dic.-2026\" = \"2026-12-06_23-27-28-786\"", "Spanish timestamp");
            check("format-run-timestamp \"12:01:02.003 AM 09-Jan-2026\" = \"2026-01-09_00-01-02-003\"", "English timestamp");
            int n=((Number)world.report("length species-names")).intValue();
            int initial=n==5?750:1500, side=n==5?159:295;
            check("total-population = "+initial+" and world-width = "+side, "Requested default counts and universe");
            check("all? patches [count turtles-here <= 1]", "Initially distinct occupied patches");
            check("actual-cluster-gap >= 30 and layout-fits? world-width", "Periodic rectangle separation");
            // Independent check against actual occupied patch centers, including seams.
            LogoList agents=(LogoList)world.report("map [a -> (list [species-id] of a [xcor] of a [ycor] of a)] sort turtles");
            double measured=Double.POSITIVE_INFINITY;
            for(int a=0;a<agents.size();a++) for(int b=a+1;b<agents.size();b++) {
                LogoList left=(LogoList)agents.get(a), right=(LogoList)agents.get(b);
                if(left.get(0).equals(right.get(0))) continue;
                double x=Math.abs(((Number)left.get(1)).doubleValue()-((Number)right.get(1)).doubleValue());
                double y=Math.abs(((Number)left.get(2)).doubleValue()-((Number)right.get(2)).doubleValue());
                measured=Math.min(measured,Math.hypot(Math.min(x,side-x),Math.min(y,side-y)));
            }
            if(Math.abs(measured-((Number)world.report("actual-cluster-gap")).doubleValue())>1e-9)
                throw new AssertionError("Rectangle geometry differs from actual periodic agent distances");

            check("is-patch? patch (max-pxcor + 1) 0 and is-patch? patch 0 (max-pycor + 1)", "Periodic axes");
            check("all? turtles [shape = item species-id species-shapes]", "Distinct species appearance");
            world.command("ask turtle 0 [setxy max-pxcor max-pycor move-to patch-at 1 1]");
            check("[xcor] of turtle 0 = 0 and [ycor] of turtle 0 = 0", "Wrap at both boundaries");
            if(n==5) {
                check("species-names = [\"rock\" \"scissors\" \"lizard\" \"paper\" \"spock\"]", "Kass/Bryla ordering");
                check("species-beats? 0 1 and species-beats? 0 2 and species-beats? 1 2 and species-beats? 1 3 and species-beats? 2 3 and species-beats? 2 4 and species-beats? 3 4 and species-beats? 3 0 and species-beats? 4 0 and species-beats? 4 1", "All ten RPSLS rules");
            } else {
                check("species-names = [\"rock\" \"fire\" \"scissors\" \"snake\" \"human\" \"tree\" \"wolf\" \"sponge\" \"paper\" \"air\" \"water\" \"dragon\" \"devil\" \"lightning\" \"gun\"]", "Lovelace canonical ordering");
            }
            world.command("foreach range length species-names [i -> if length filter [j -> species-beats? i j] range length species-names != (length species-names - 1) / 2 [error \"Unbalanced tournament\"]]");
            // Every ordered pair is resolved in both interaction modes, including ties.
            for(boolean kill: new boolean[]{true,false}) {
                world.command("set kill-used? "+kill+" foreach range length species-names [i -> foreach range length species-names [j ->"
                    + " clear-turtles set step-deaths 0 set step-conversions 0 set step-encounters 0"
                    + " create-turtles 1 [set species-id i setxy 0 0 apply-appearance]"
                    + " create-turtles 1 [set species-id j setxy 0 0 apply-appearance]"
                    + " let expected ifelse-value (i = j or species-beats? i j) [i] [j]"
                    + " resolve-encounters update-counts"
                    + " if step-encounters != 1 [error \"Pair counter\"]"
                    + " ifelse i = j [if total-population != 2 or step-deaths + step-conversions != 0 [error \"Tie\"]]"
                    + " [if not all? turtles [species-id = expected and shape = item expected species-shapes and color = item expected species-colors] [error \"Wrong survivor or converted appearance\"]"
                    + " ifelse kill-used? [if total-population != 1 or step-deaths != 1 or step-conversions != 0 [error \"Kill accounting\"]]"
                    + " [if total-population != 2 or step-conversions != 1 or step-deaths != 0 [error \"Convert accounting\"]]]]]");
            }
            // Three survivors can have a dominant species or still form a cycle.
            world.command("clear-turtles foreach [0 1 2] [i -> create-turtles 1 [set species-id i]] update-counts");
            check("definitive-winner = \"rock\" and outcome-basis = \"inferred-dominates-all-survivors\"", "Dominant survivor inferred with three remaining species");
            String cycle=n==5?"[0 2 4]":"[0 5 10]";
            world.command("clear-turtles foreach "+cycle+" [i -> create-turtles 1 [set species-id i]] update-counts");
            check("definitive-winner = \"unresolved\"", "Surviving cycle remains unresolved");
            world.command("clear-turtles foreach but-first range length species-names [i -> create-turtles 1 [set species-id i]] update-counts");
            check("definitive-winner = \"unresolved\"", "First extinction alone is insufficient");
            for(String layout: new String[]{"rectangular-clusters","random"}) for(boolean kill: new boolean[]{true,false}) {
                world.command("set agents-per-species 10 set min-cluster-gap 3 set seed 42 set initial-layout \""+layout+"\" set kill-? "+kill+" set max-steps 100 set save-history? true setup");
                world.command("repeat 100 [go-for-horizon if total-population != sum initial-counts - total-deaths [error \"Population accounting\"] if total-population < 1 [error \"Impossible total extinction\"] if not kill-used? and total-deaths != 0 [error \"Conversion deaths\"] if kill-used? and total-conversions != 0 [error \"Kill conversions\"]]");
                check("ticks = 100 and length population-history = 101", "Complete fixed horizon and history");
                String trajectory=world.report("population-history").toString();
                world.command("setup repeat 100 [go-for-horizon]");
                if(!trajectory.equals(world.report("population-history").toString())) throw new AssertionError("Seed replay differs");
                // Changing controls must not rewrite frozen run metadata.
                world.command("set kill-? not kill-used? set agents-per-species 11");
                String replayConfig=world.report("initial-config").toString();
                world.command("set initial-layout \"random\"");
                if(!replayConfig.equals(world.report("initial-config").toString())) throw new AssertionError("Configuration mutated");
            }
            Path folder=Path.of(args.length>1?args[1]:Files.createTempDirectory("rps-extended-").toString()).toAbsolutePath();
            Files.createDirectories(folder);
            world.command("export-results \""+folder.resolve(n==5?"rpsls":"rps15")+"\"");
            var rows=Files.readAllLines(folder.resolve((n==5?"rpsls":"rps15")+"-populations.csv"));
            if(rows.size()!=102 || rows.get(0).split(",").length!=n+9) throw new AssertionError("Dynamic CSV schema");
            System.out.println("PASS "+n+" species: defaults, geometry, all matchups, inference, both layouts/modes, seed replay and exports; files in "+folder);
        } catch(Throwable e) {e.printStackTrace(); exit=1;}
        finally {if(world!=null) world.dispose();}
        System.exit(exit);
    }
}
