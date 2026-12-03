package io.github.kkhos.marvellcg;

/** Reviewed bundled presentation/server code, not mutable user game data. */
final class BundleUpdatePolicy {
    private BundleUpdatePolicy() {}
    static boolean shouldRefresh(String path) {
        if (path.startsWith("public/") || path.startsWith("assets/sounds/")) return true;
        switch (path) {
            case "engine/device/web/server/server_new_game.py":
            case "engine/device/web/server/server_get.py":
            case "engine/device/web/server/server_files.py":
            case "engine/network/net_lib.py":
            case "engine/network/web_server.py":
            case "game/message/message.py":
            case "game/message/sender/sender_card.py":
            case "game/message/sender/sender_damage.py":
            case "game/message/sender/sender_enemy.py":
            case "game/message/sender/sender_round.py":
            case "game/message/sender/sender_scheme.py":
            case "game/message/sender/sender_unit.py":
            case "game/world/world_render.py":
            case "game/render/descriptor/world.py":
            case "game/render/to_descriptor.py":
                return true;
            default:
                return false;
        }
    }
}
