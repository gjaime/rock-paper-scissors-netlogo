import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import org.nlogo.headless.HeadlessWorkspace;

/** Export actual NetLogo world frames; the Python recorder assembles the GIF. */
public class RecordDemo {
    static String quoted(String value) {
        return "\"" + value.replace("\\", "\\\\").replace("\"", "\\\"") + "\"";
    }
    static int number(HeadlessWorkspace world, String reporter) throws Exception {
        return ((Number) world.report(reporter)).intValue();
    }
    static void frame(HeadlessWorkspace world, Path folder, int index, PrintWriter rows) throws Exception {
        String name = String.format("frame-%05d.png", index);
        world.command("export-view " + quoted(folder.resolve(name).toString()));
        rows.printf("%s,%d,%d,%d,%d,%d%n", name, number(world,"ticks"),
            number(world,"rock-count"), number(world,"paper-count"),
            number(world,"scissors-count"), number(world,"total-population"));
    }
    public static void main(String[] args) throws Exception {
        HeadlessWorkspace world = null;
        int exit = 0;
        try {
            Path model = Path.of(args[0]).toAbsolutePath();
            Path folder = Path.of(args[1]).toAbsolutePath();
            int steps = Integer.parseInt(args[2]), every = Integer.parseInt(args[3]);
            int seed = Integer.parseInt(args[4]), population = Integer.parseInt(args[5]);
            String layout = args[6], mode = args[7];
            Files.createDirectories(folder);
            world = HeadlessWorkspace.newInstance();
            world.open(model.toString());
            world.command("set initial-rocks " + population + " set initial-papers " + population
                + " set initial-scissors " + population + " set initial-layout " + quoted(layout)
                + " set kill-? " + mode.equals("kill") + " set seed " + seed
                + " set movement-mode \"random\""
                + " set max-steps " + steps
                + " set auto-world-size? true set show-log? false set save-history? true setup");
            try (PrintWriter rows = new PrintWriter(folder.resolve("frames.csv").toFile())) {
                rows.println("file,step,rock,paper,scissors,total");
                int index = 0;
                frame(world, folder, index, rows);
                while (number(world,"ticks") < steps) {
                    int advance = Math.min(every, steps-number(world,"ticks"));
                    world.command("repeat " + advance + " [go-for-horizon]");
                    frame(world, folder, ++index, rows);
                }
            }
            String id = world.report("run-id").toString();
            world.command("export-results " + quoted(folder.resolve(id).toString()));
            System.out.println("Captured real NetLogo frames through step " + steps + ".");
        } catch (Throwable error) {
            error.printStackTrace(); exit = 1;
        } finally {
            if (world != null) world.dispose();
        }
        System.exit(exit);
    }
}
