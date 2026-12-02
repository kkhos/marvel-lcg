package io.github.kkhos.marvelchampionsjs;

import java.io.*;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.util.HashSet;
import java.util.Set;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/** Installs only the reviewed archive. Staging prevents a partial install from launching. */
public final class ZipInstaller {
    public static final String SHA256 = "560d93cd148f02b4b98f1947d4348a48da6ebe58b33c3305f76affe4dd4e2e21";
    public static final String PREFIX = "marvel-champions-mobile-final/marvel-champions-mobile/";
    private static final long MAX_ZIP = 220L * 1024 * 1024;
    private static final long MAX_EXPANDED = 350L * 1024 * 1024;
    private static final String[] REQUIRED = {"index.html","engine.js","packs/index.js","deck.js",
        "campaigns.js","fx.js","online.js","ui.js","fonts/ChampionsIcons.ttf","packs/core.data.js","packs/core.js"};
    private ZipInstaller() {}

    static boolean installed(File dir) {
        if (!new File(dir, ".installed").isFile()) return false;
        for (String path : REQUIRED) if (!new File(dir, path).isFile()) return false;
        return true;
    }

    static void delete(File dir) throws IOException {
        if (dir.isDirectory()) {
            File[] children = dir.listFiles();
            if (children == null) throw new IOException("파일 목록을 읽을 수 없습니다.");
            for (File child : children) delete(child);
        }
        if (dir.exists() && !dir.delete()) throw new IOException("임시 파일을 정리하지 못했습니다.");
    }

    public static void install(InputStream source, File parent) throws Exception {
        install(source, parent, SHA256);
    }

    static void install(InputStream source, File parent, String expectedHash) throws Exception {
        File current = new File(parent, "game");
        if (installed(current)) throw new IOException("이미 설치되어 있습니다.");
        File staging = new File(parent, "game-staging");
        File archive = new File(parent, "source-staging.zip");
        delete(staging);
        delete(archive);
        if (!staging.mkdirs()) throw new IOException("설치 폴더를 만들 수 없습니다.");
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            byte[] buf = new byte[65536];
            long total = 0;
            try (OutputStream out = new BufferedOutputStream(new FileOutputStream(archive))) {
                int n;
                while ((n = source.read(buf)) != -1) {
                    total += n;
                    if (total > MAX_ZIP) throw new IOException("ZIP 용량 제한 초과");
                    md.update(buf, 0, n);
                    out.write(buf, 0, n);
                }
            }
            StringBuilder hex = new StringBuilder();
            for (byte b : md.digest()) hex.append(String.format(java.util.Locale.ROOT, "%02x", b & 255));
            if (!hex.toString().equals(expectedHash)) throw new IOException("원본 ZIP이 일치하지 않습니다. 0.1.8 원본 ZIP을 선택하세요.");

            Set<String> paths = new HashSet<>();
            int count = 0;
            long expanded = 0;
            String root = staging.getCanonicalPath() + File.separator;
            try (ZipInputStream zip = new ZipInputStream(new BufferedInputStream(new FileInputStream(archive)))) {
                ZipEntry entry;
                while ((entry = zip.getNextEntry()) != null) {
                    if (++count > 10000) throw new IOException("파일 수 제한 초과");
                    String name = entry.getName();
                    if (!name.startsWith(PREFIX)) {
                        if (entry.isDirectory() && PREFIX.startsWith(name)) continue;
                        throw new IOException("예상하지 못한 ZIP 구조");
                    }
                    String rel = name.substring(PREFIX.length());
                    if (rel.isEmpty() && entry.isDirectory()) continue;
                    if (rel.isEmpty() || rel.indexOf('\\') >= 0 || rel.startsWith("/") ||
                        java.util.Arrays.asList(rel.split("/")).contains("..") ||
                        java.util.Arrays.asList(rel.split("/")).contains("."))
                        throw new IOException("안전하지 않은 ZIP 경로");
                    if (!paths.add(rel)) throw new IOException("중복 ZIP 경로");
                    File dest = new File(staging, rel);
                    if (!dest.getCanonicalPath().startsWith(root)) throw new IOException("ZIP 경로 이탈");
                    if (entry.isDirectory()) {
                        if (!dest.isDirectory() && !dest.mkdirs()) throw new IOException("폴더 생성 실패");
                    } else {
                        File p = dest.getParentFile();
                        if (!p.isDirectory() && !p.mkdirs()) throw new IOException("폴더 생성 실패");
                        try (OutputStream out = new BufferedOutputStream(new FileOutputStream(dest))) {
                            int n;
                            while ((n = zip.read(buf)) != -1) {
                                expanded += n;
                                if (expanded > MAX_EXPANDED) throw new IOException("압축 해제 용량 제한 초과");
                                out.write(buf, 0, n);
                            }
                        }
                    }
                    zip.closeEntry();
                }
            }
            for (String path : REQUIRED) if (!new File(staging, path).isFile()) throw new IOException("필수 파일 누락: " + path);
            // Marker is created last. Never erase a successfully installed game.
            if (!new File(staging, ".installed").createNewFile()) throw new IOException("설치 기록 실패");
            if (current.exists()) delete(current);
            if (!staging.renameTo(current)) throw new IOException("설치 완료 처리 실패");
        } finally {
            delete(archive);
            delete(staging);
        }
    }
}
