import java.nio.file.Files;
import java.nio.file.Path;
import org.nlogo.headless.HeadlessWorkspace;

/** Check timestamps and immutable experiment metadata against NetLogo itself. */
public class VerifyExports {
    static HeadlessWorkspace world;
    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }
    static void checkLogo(String expression, String message) throws Exception {
        check(Boolean.TRUE.equals(world.report(expression)), message);
    }
    public static void main(String[] args) throws Exception {
        int exit = 0;
        try {
            world = HeadlessWorkspace.newInstance();
            world.open(Path.of(args[0]).toAbsolutePath().toString());
            check("2026-12-06_23-27-28-786".equals(world.report("format-run-timestamp \"11:27:28.786 p. m. 06-dic.-2026\"")), "Spanish localized month and period");
            check("2026-01-09_00-01-02-003".equals(world.report("format-run-timestamp \"12:01:02.003 a. m. 09-ene.-2026\"")), "Spanish midnight");
            check("2026-12-06_00-01-02-003".equals(world.report("format-run-timestamp \"12:01:02.003 AM 06-Dec-2026\"")), "Midnight timestamp");
            check("2026-12-06_12-01-02-003".equals(world.report("format-run-timestamp \"12:01:02.003 PM 06-Dec-2026\"")), "Noon timestamp");
            check("2026-01-09_20-01-02-003".equals(world.report("format-run-timestamp \"08:01:02.003 PM 09-Jan-2026\"")), "Sortable timestamp fields");
            world.command("set initial-rocks 25 set initial-papers 25 set initial-scissors 25 set auto-world-size? false set world-side 30 set max-steps 20 set seed 7 set show-log? false set save-history? true setup");
            String id = world.report("run-id").toString();
            check(id.matches("\\d{4}-\\d{2}-\\d{2}_\\d{2}-\\d{2}-\\d{2}-\\d{3}"), "Timestamp must be a portable filename");
            checkLogo("all? rocks [shape = \"circle\"] and all? papers [shape = \"square\"] and all? scissors [shape = \"x\"]", "Requested species shapes");
            checkLogo("all? turtles [size = 1.4]", "Shapes must be visible at the default view size");
            String initial = world.report("initial-config").toString();
            world.command("repeat 5 [go] set initial-rocks 2000 set world-side 500 set seed 99 set max-steps 999");
            check(initial.equals(world.report("initial-config").toString()), "Control edits must not alter the initial configuration");
            Path folder = Files.createTempDirectory("rps-timestamp-export-");
            String prefix = folder.resolve(id).toString();
            world.command("export-results \""+prefix+"\"");
            var populations = Files.readAllLines(Path.of(prefix+"-populations.csv"));
            check(populations.size()==7, "Population CSV must contain steps zero to five plus the header");
            String config = Files.readString(Path.of(prefix+"-config.csv"));
            check(config.contains("initial_rocks,25") && config.contains("initial_total_agents,75"), "Initial family sizes");
            check(config.contains("initial_rock_occupied_patches,25"), "Initial occupied patches per family");
            check(config.contains("world_width,30") && config.contains("world_height,30") && config.contains("world_patch_count,900"), "Actual universe dimensions and patch count");
            check(config.contains("seed,7") && config.contains("step_limit,20"), "Actual initial seed and limit, rather than edited controls");
            check(config.contains("wrap_x,true") && config.contains("wrap_y,true") && config.contains("layout,interior-Y"), "Periodic geometry and layout");
            check(config.contains("scissors_shape,x") && config.contains("run_id,"+id), "Shape and run identity metadata");
            var summary = Files.readAllLines(Path.of(prefix+"-summary.csv"));
            check(summary.size()==2 && summary.get(0).split(",").length==29, "Linked summary schema");
            check(summary.get(1).contains(id), "Summary identity");
            String free = world.report("available-export-prefix \""+folder+"\"").toString();
            check(free.equals(prefix+"_1"), "Existing runs must not be overwritten");
            world.command("export-results \""+prefix+"\"");
            check(initial.equals(world.report("initial-config").toString()), "Repeated export keeps the original metadata");
            String direct = folder.resolve("direct-save").toString();
            world.command("set run-export-prefix \""+direct+"\" save-run");
            check(Files.exists(Path.of(direct+"-populations.csv")) && Files.exists(Path.of(direct+"-summary.csv")) && Files.exists(Path.of(direct+"-config.csv")), "The actual button procedure saves all files without a GUI dialog");
            System.out.println("PASS: timestamp formatting, shapes, immutable initial settings, full population history, three CSV files and filename collision handling.");
            System.out.println("Example export: "+prefix);
        } catch (Throwable error) {
            error.printStackTrace();
            exit=1;
        } finally {
            if (world!=null) world.dispose();
        }
        System.exit(exit);
    }
}
