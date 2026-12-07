import java.nio.file.Path;
import org.nlogo.headless.HeadlessWorkspace;

/** Verify fixed-horizon conversion retains an absorbing tail without changing RNG. */
public class VerifyHorizon {
    static HeadlessWorkspace world;
    static void check(String expression, String message) throws Exception {
        if (!Boolean.TRUE.equals(world.report(expression))) throw new AssertionError(message);
    }
    public static void main(String[] args) throws Exception {
        int exit = 0;
        try {
            world = HeadlessWorkspace.newInstance();
            world.open(Path.of(args[0]).toAbsolutePath().toString());
            String setup = "set initial-rocks 10 set initial-papers 10 set initial-scissors 10 "
                + "set initial-layout \"random\" set kill-? false set seed 77 "
                + "set auto-world-size? false set world-side 30 set max-steps 40 "
                + "set show-log? false set save-history? true setup";
            world.command(setup + " repeat 5 [go]");
            Object expected = world.report("population-history");
            world.command(setup + " repeat 5 [go-for-horizon]");
            if (!expected.equals(world.report("population-history")))
                throw new AssertionError("Horizon control must preserve the original trajectory and RNG");
            world.command("ask turtles [set breed rocks set shape \"circle\" set color orange] "
                + "update-counts set finished? true set run-status \"fixation\" "
                + "repeat 35 [go-for-horizon]");
            check("ticks = 40 and finished?", "Requested horizon reached after early fixation");
            check("length population-history = 41", "Every step zero through forty retained");
            check("total-population = 30 and total-deaths = 0", "Conversion preserves all agents");
            check("living-species = 1 and run-status = \"fixation\"", "Absorbing state labeled correctly");
            check("rock-extinction-step = -1 and paper-extinction-step = 6 and scissors-extinction-step = 6",
                "Extinction times remain separate from the terminal observation time");
            world.command("repeat 3 [go-for-horizon]");
            check("ticks = 40 and length population-history = 41", "No advancement beyond the horizon");
            System.out.println("PASS: fixed horizon, retained post-fixation tail, unchanged RNG, constant total and extinction timestamps.");
        } catch (Throwable error) {
            error.printStackTrace(); exit = 1;
        } finally {
            if (world != null) world.dispose();
        }
        System.exit(exit);
    }
}
