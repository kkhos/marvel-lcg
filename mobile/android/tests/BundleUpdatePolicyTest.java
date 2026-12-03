package io.github.kkhos.marvellcg;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;

public final class BundleUpdatePolicyTest {
    public static void main(String[] args) throws Exception {
        String[] required = {
            "game/message/sender/sender_unit.py",
            "game/world/world_render.py",
            "game/render/descriptor/world.py",
            "game/render/to_descriptor.py",
            "public/js/marvel/client.js",
            "public/js/marvel/mobile-comic-hit.js"
        };
        String[] preserve = {"data/save/example.json", "deck/user.json", "assets/pics/user.png",
            "game/card/face/attribute/can_health.py", "launch.json", ".installed"};
        Path root = Files.createTempDirectory("marvel-update-policy");
        try {
            for (String path : required) {
                Path f=root.resolve(path);Files.createDirectories(f.getParent());Files.writeString(f,"old");
                if (BundleUpdatePolicy.shouldRefresh(path)) Files.writeString(f,"new");
                if (!Files.readString(f).equals("new")) throw new AssertionError("Stale module on upgrade: "+path);
            }
            for (String path : preserve) {
                Path f=root.resolve(path);Files.createDirectories(f.getParent());Files.writeString(f,"user");
                if (BundleUpdatePolicy.shouldRefresh(path)) Files.writeString(f,"new");
                if (!Files.readString(f).equals("user")) throw new AssertionError("Unexpected overwrite: "+path);
            }
            System.out.println("Existing-install refresh and preservation policy passed");
        } finally {
            try(var files=Files.walk(root)) {
                for(Path path:files.sorted(Comparator.reverseOrder()).toList()) Files.delete(path);
            }
        }
    }
}
