import java.nio.file.Files;
import java.nio.file.Path;
import org.nlogo.headless.HeadlessWorkspace;

/** Integration checks run against the actual NetLogo engine, without a GUI. */
public class VerifyModel {
    static HeadlessWorkspace world;
    static int checks;

    static void check(String expression, String message) throws Exception {
        if (!Boolean.TRUE.equals(world.report(expression))) {
            throw new AssertionError(message + " (" + expression + ")");
        }
        checks++;
    }

    static void configure(int population, int side, int limit, int seed) throws Exception {
        world.command("set initial-rocks " + population + " set initial-papers " + population
            + " set initial-scissors " + population + " set world-side " + side
            + " set max-steps " + limit + " set seed " + seed
            + " set auto-world-size? false set show-log? false set save-history? true set log-every 10 setup");
    }

    static String trajectory(boolean log) throws Exception {
        configure(25, 30, 500, 734);
        world.command("set show-log? " + log);
        while (!Boolean.TRUE.equals(world.report("finished?"))) {
            world.command("go");
        }
        return world.report("population-history").toString();
    }

    static void verify() throws Exception {
        world.command("setup");
        check("rock-count = 200 and paper-count = 200 and scissors-count = 200", "Default populations");
        check("ticks = 0 and length population-history = 1", "Initial observation must be retained");
        check("world-width = 100 and world-height = 100", "Default world dimensions");
        check("not finished? and total-population = 600", "Default initial status");
        check("all? rocks [shape = \"circle\"] and all? papers [shape = \"square\"] and all? scissors [shape = \"x\"]", "Species shapes");

        check("all? rocks [xcor >= 21 and xcor <= 30 and ycor >= 54 and ycor <= 73]", "Rock formation on the upper-left Y arm");
        check("all? scissors [xcor >= 69 and xcor <= 78 and ycor >= 54 and ycor <= 73]", "Scissors formation on the upper-right Y arm");
        check("all? papers [xcor >= 45 and xcor <= 54 and ycor >= 12 and ycor <= 31]", "Paper formation on the lower Y arm");
        check("count patches with [any? turtles-here] = 600", "Filled formations: one agent per patch");
        check("all? turtles [xcor > min-pxcor and xcor < max-pxcor and ycor > min-pycor and ycor < max-pycor]", "All formations start inside the boundaries");
        check("min [min [distance myself] of scissors] of rocks > 20", "Upper groups are separated through periodic boundaries");
        check("min [min [distance myself] of papers] of rocks > 20 and min [min [distance myself] of papers] of scissors > 20", "Lower group is separated from both upper groups");
        world.command("repeat 10 [go]");
        check("total-population = 600 and total-deaths = 0", "No immediate cross-border deaths in the first ten steps");
        world.command("set initial-rocks 400 set initial-papers 400 set initial-scissors 400 set auto-world-size? true setup");
        check("world-side = 142 and world-width = 142 and world-height = 142", "World size scales with population");
        check("total-population / count patches <= 0.06", "Automatic initial density");
        check("count patches with [any? turtles-here] = 1200", "Larger formations remain disjoint");
        String[] species = {"rocks", "papers", "scissors"};
        for (int a = 0; a < 3; a++) {
            for (int b = 0; b < 3; b++) {
                world.command("clear-turtles set step-encounters 0 set step-deaths 0 create-"
                    + species[a] + " 1 [setxy 0 0] create-" + species[b] + " 1 [setxy 0 0]"
                    + " resolve-encounters update-counts");
                check("step-encounters = 1", "Exactly one encounter for a pair");
                if (a == b) {
                    check("total-population = 2 and step-deaths = 0", "Equal species tie");
                } else {
                    int winning = ((a - b + 3) % 3 == 1) ? a : b;
                    check("count " + species[winning] + " = 1 and total-population = 1 and step-deaths = 1",
                        "Classic rules for " + species[a] + " vs " + species[b]);
                }
            }
        }
        System.out.println("PASS: all nine ordered matchups and ties");

        configure(30, 30, 400, 52);
        world.command("ask turtles [setxy 0 0] set step-encounters 0 set step-deaths 0 resolve-encounters update-counts");
        check("step-encounters = 45 and step-deaths <= 45 and total-population >= 45", "Disjoint pairs in a crowded patch");

        configure(100, 100, 400, 42);
        world.command("ask turtles [setxy 0 0] go");
        check("all? turtles [member? xcor [0 1 99] and member? ycor [0 1 99] and not (xcor = 0 and ycor = 0)]",
            "One neighboring patch per step, with periodic boundaries");
        check("any? turtles with [xcor = 99 or ycor = 99]", "Wrapping must be active");

        for (int seed = 1; seed <= 5; seed++) {
            configure(30, 30, 400, seed);
            while (!Boolean.TRUE.equals(world.report("finished?"))) {
                world.command("let previous-total total-population let previous-rocks rock-count"
                    + " let previous-papers paper-count let previous-scissors scissors-count go"
                    + " if total-population != previous-total - step-deaths [error \"Death accounting\"]"
                    + " if rock-count > previous-rocks or paper-count > previous-papers or scissors-count > previous-scissors"
                    + " [error \"A species cannot reproduce\"]");
                check("total-population >= 1 and total-population + total-deaths = 90", "Population conservation with deaths");
                check("total-population = count turtles and living-species >= 1", "Counters match actual agents");
                check("length population-history = ticks + 1", "One history record per step");
                check("step-deaths <= step-encounters and step-encounters <= floor ((total-population + step-deaths) / 2)", "Each agent fights at most once");
            }
            check("ticks <= step-limit", "Stop at the configured step limit");
            check("(run-status = \"fixation\" and living-species = 1 and winner != \"unresolved\") or (run-status = \"step-limit\" and living-species > 1 and winner = \"unresolved\")", "Censoring must not be called a victory");
            check("(rock-count = 0) = (rock-extinction-step >= 0) and (paper-count = 0) = (paper-extinction-step >= 0) and (scissors-count = 0) = (scissors-extinction-step >= 0)", "Extinction steps agree with final counts");
        }
        System.out.println("PASS: movement, wrapping, accounting, termination and history across five seeds");

        String first = trajectory(false);
        String second = trajectory(true);
        if (!first.equals(second)) throw new AssertionError("Logging must not change a seeded trajectory");
        checks++;
        System.out.println("PASS: reproducibility and independence from visible logging");

        Path temporary = Files.createTempDirectory("rps-verification-");
        String prefix = temporary.resolve("sample").toString();
        world.command("export-results \"" + prefix + "\"");
        var history = Files.readAllLines(Path.of(prefix + "-populations.csv"));
        int steps = ((Number) world.report("ticks")).intValue();
        if (history.size() != steps + 2) throw new AssertionError("CSV must include a header and step zero");
        if (history.get(0).split(",").length != 12 || history.get(1).split(",").length != 12)
            throw new AssertionError("Population CSV columns");
        var summary = Files.readAllLines(Path.of(prefix + "-summary.csv"));
        if (summary.size() != 2 || summary.get(0).split(",").length != 29 || summary.get(1).split(",").length != 29)
            throw new AssertionError("Summary CSV columns");
        world.command("export-all-plots \"" + temporary.resolve("plots.csv") + "\"");
        String plots = Files.readString(temporary.resolve("plots.csv"));
        if (!plots.contains("Population by species") || !plots.contains("Total population"))
            throw new AssertionError("Both plots must be exportable");
        checks += 4;

        configure(1, 5, 0, 9);
        check("finished? and ticks = 0 and run-status = \"step-limit\" and winner = \"unresolved\"", "Zero-step limit");
        world.command("set world-side 30 set initial-rocks 5 set initial-papers 0 set initial-scissors 0 setup");
        check("finished? and ticks = 0 and winner = \"rock\" and run-status = \"fixation\"", "A single initial species is already fixed");
        check("paper-extinction-step = 0 and scissors-extinction-step = 0 and rock-extinction-step = -1", "Initially absent species");
        world.command("go");
        check("ticks = 0 and length population-history = 1", "Finished runs must not advance or duplicate history");
        boolean rejected = false;
        try {
            world.command("set initial-rocks 0 setup");
        } catch (Exception expected) {
            rejected = true;
        }
        if (!rejected) throw new AssertionError("An empty initial population must be rejected");
        checks++;
        System.out.println("PASS: CSV exports, plots, boundary cases and parameter validation");
    }

    public static void main(String[] args) throws Exception {
        int exit = 0;
        try {
            if (args.length != 1) throw new IllegalArgumentException("Pass the path to rock-paper-scissors.nlogox");
            world = HeadlessWorkspace.newInstance();
            world.open(Path.of(args[0]).toAbsolutePath().toString());
            verify();
            System.out.println("All " + checks + " checks passed.");
        } catch (Throwable error) {
            error.printStackTrace();
            exit = 1;
        } finally {
            if (world != null) world.dispose();
        }
        System.exit(exit);
    }
}
