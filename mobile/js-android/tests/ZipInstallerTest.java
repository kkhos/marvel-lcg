package io.github.kkhos.marvelchampionsjs;
import java.io.*;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.util.zip.*;

public final class ZipInstallerTest {
    static byte[] zip(boolean unsafe, boolean missing) throws Exception {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        try (ZipOutputStream z = new ZipOutputStream(out)) {
            String[] names={"index.html","engine.js","packs/index.js","deck.js","campaigns.js","fx.js",
                "online.js","ui.js","fonts/ChampionsIcons.ttf","packs/core.data.js","packs/core.js"};
            for(String name:names) {
                if(missing && name.equals("engine.js"))continue;
                z.putNextEntry(new ZipEntry(ZipInstaller.PREFIX+name)); z.write("fixture".getBytes());z.closeEntry();
            }
            if(unsafe){z.putNextEntry(new ZipEntry(ZipInstaller.PREFIX+"../escape"));z.write(1);z.closeEntry();}
        }
        return out.toByteArray();
    }
    static String hash(byte[] bytes) throws Exception {
        return java.util.HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
    }
    static void reject(File root,byte[] data,String hash) throws Exception {
        boolean rejected=false;
        try{ZipInstaller.install(new ByteArrayInputStream(data),root,hash);}catch(IOException e){rejected=true;}
        if(!rejected||ZipInstaller.installed(new File(root,"game"))||new File(root,"game-staging").exists())
            throw new AssertionError("bad archive was installed");
    }
    public static void main(String[] args) throws Exception {
        File root=Files.createTempDirectory("mc-zip-test").toFile();
        try{
            byte[] valid=zip(false,false),unsafe=zip(true,false),missing=zip(false,true);
            reject(root,valid,"bad");reject(root,unsafe,hash(unsafe));reject(root,missing,hash(missing));
            ZipInstaller.install(new ByteArrayInputStream(valid),root,hash(valid));
            if(!ZipInstaller.installed(new File(root,"game")))throw new AssertionError("missing game");
            boolean blocked=false;
            try{ZipInstaller.install(new ByteArrayInputStream(valid),root,hash(valid));}catch(IOException e){blocked=true;}
            if(!blocked||!ZipInstaller.installed(new File(root,"game")))throw new AssertionError("reinstall damaged game");
            System.out.println("ZIP importer checks passed");
        } finally {ZipInstaller.delete(root);}
    }
}
