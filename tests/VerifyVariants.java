import java.nio.file.Files;
import java.nio.file.Path;
import org.nlogo.headless.HeadlessWorkspace;

/** Verify both initial layouts and both interaction rules in NetLogo. */
public class VerifyVariants {
    static HeadlessWorkspace world;
    static void check(String expression, String message) throws Exception {
        if (!Boolean.TRUE.equals(world.report(expression))) throw new AssertionError(message);
    }
    static void setup(String layout, boolean kill, int seed) throws Exception {
        world.command("set initial-rocks 25 set initial-papers 25 set initial-scissors 25 set world-side 30"
            + " set auto-world-size? false set show-log? false set save-history? true set max-steps 200"
            + " set seed "+seed+" set initial-layout \""+layout+"\" set kill-? "+kill+" setup");
    }
    public static void main(String[] args) throws Exception {
        int exit=0;
        try {
            world=HeadlessWorkspace.newInstance();
            world.open(Path.of(args[0]).toAbsolutePath().toString());
            String[] species={"rocks","papers","scissors"};
            String[] shapes={"circle","square","x"};
            for (boolean kill:new boolean[]{true,false}) {
                setup("interior-Y",kill,42);
                for(int a=0;a<3;a++) for(int b=0;b<3;b++) {
                    world.command("clear-turtles set step-deaths 0 set step-encounters 0 set step-conversions 0 create-"+species[a]+" 1 [setxy 0 0] create-"+species[b]+" 1 [setxy 0 0] resolve-encounters update-counts");
                    if(a==b) check("total-population = 2 and step-deaths = 0 and step-conversions = 0","Equal species tie in both modes");
                    else {
                        int winner=((a-b+3)%3==1)?a:b;
                        if(kill) check("total-population = 1 and count "+species[winner]+" = 1 and step-deaths = 1 and step-conversions = 0","Classic elimination");
                        else check("total-population = 2 and count "+species[winner]+" = 2 and step-deaths = 0 and step-conversions = 1 and all? turtles [shape = \""+shapes[winner]+"\"]","Conversion adopts winning species and shape");
                    }
                }
            }
            System.out.println("PASS: all ordered matchups in elimination and conversion modes");
            for(String layout:new String[]{"interior-Y","random"}) for(boolean kill:new boolean[]{true,false}) for(int seed=1;seed<=3;seed++) {
                setup(layout,kill,seed);
                check("count patches with [any? turtles-here] = 75","No initial overlaps in either layout");
                String initial=world.report("initial-config").toString();
                world.command("set kill-? not kill-used?");
                world.command("repeat 200 [if not finished? [let previous-total total-population go"
                    + " if total-population != previous-total - step-deaths [error \"Population accounting\"]"
                    + " if total-population < 1 [error \"Complete extinction is impossible\"]"
                    + " if step-deaths + step-conversions > step-encounters [error \"At most one decisive action per pair\"]"
                    + " if not kill-used? and (total-population != 75 or total-deaths != 0) [error \"Conversion must conserve population\"]"
                    + " if kill-used? and total-conversions != 0 [error \"Kill mode must not convert\"]"
                    + " if length population-history != ticks + 1 [error \"Every tick must be recorded\"]]]");
                check("total-population = count turtles", "Counters match live agents");
                if(!initial.equals(world.report("initial-config").toString())) throw new AssertionError("Mode configuration must remain frozen at Setup");
                if(!kill) check("total-conversions > 0", "Conversion encounters occurred");
            }
            setup("random",false,42);
            String positions=world.report("map [agent -> (list ([who] of agent) ([xcor] of agent) ([ycor] of agent))] (sort turtles)").toString();
            setup("random",false,42);
            if(!positions.equals(world.report("map [agent -> (list ([who] of agent) ([xcor] of agent) ([ycor] of agent))] (sort turtles)").toString())) throw new AssertionError("Seeded random layout must reproduce");
            world.command("repeat 50 [go]");
            Path folder=Files.createTempDirectory("rps-conversion-");
            String prefix=folder.resolve("random-convert").toString();
            world.command("export-results \""+prefix+"\"");
            String config=Files.readString(Path.of(prefix+"-config.csv"));
            if(!config.contains("layout,random") || !config.contains("kill_mode,false") || !config.contains("interaction_mode,convert")) throw new AssertionError("Export must identify both selected modes");
            var rows=Files.readAllLines(Path.of(prefix+"-populations.csv"));
            if(rows.get(0).split(",").length!=12) throw new AssertionError("Conversion counters must be in the population CSV");
            System.out.println("PASS: both layouts, constant population, frozen settings, reproducibility and exported conversion metadata across three seeds");
        } catch(Throwable error) {
            error.printStackTrace();exit=1;
        } finally {if(world!=null) world.dispose();}
        System.exit(exit);
    }
}
