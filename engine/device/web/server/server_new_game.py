from core import *
from aiohttp import web
from engine.device.web.server.server_base import GameServerBase

from engine.lib import Json
from engine.log import Log
from game.puzzle.puzzle_data import PuzzleData
from game.game_run.game_new import NewGameDescriptor
from game.game_run.campaign_settings import CampaignSettings

MOBILE_STAGES = {
    "rise_of_red_skull": {
        "Crossbones": "crossbones",
        "Absorbing Man": "absorbing_man",
        "Taskmaster": "taskmaster",
        "Zola": "zola",
        "Red Skull": "red_skull",
    },
    "galaxys_most_wanted": {
        "Brotherhood Of Badoon": "brotherhood_of_badoon",
        "Infiltrate the Museum": "infiltrate_the_museum",
        "Escape the Museum": "escape_the_museum",
        "Nebula": "nebula",
        "Ronan the Accuser": "ronan",
    },
    "mad_titans_shadow": {
        "Ebony Maw": "ebony_maw",
        "The Tower Defense": "the_tower_defense",
        "Thanos": "thanos",
        "Hela": "hela",
        "Loki": "loki",
    },
    "sinister_motives": {
        "Sandman": "sandman",
        "Venom": "venom",
        "Mysterio": "mysterio",
        "Sinister Six": "sinister_six",
        "Venom Goblin": "venom_goblin",
    },
    "mutant_genesis": {
        "Sabretooth": "sabretooth",
        "Sentinel": "project_wideawake",
        "Master Mold": "master_mold",
        "Mansion Attack": "mansion_attack",
        "Magneto": "magneto",
    },
    "next_evolution": {
        "Morlock Siege": "morlock_siege",
        "On the Run": "on_the_run",
        "Juggernaut": "juggernaut",
        "Mister Sinister": "mister_sinister",
        "Stryfe": "stryfe",
    },
    "age_of_apocalypse": {
        "Unus": "unus",
        "Four Horsemen": "four_horsemen",
        "Apocalypse": "apocalypse",
        "Dark Beast": "dark_beast",
        "En Sabah Nur": "en_sabah_nur",
    },
    "agents_of_shield": {
        "Black Widow": "black_widow",
        "Batroc": "batroc",
        "M.O.D.O.K.": "modok",
        "Thunderbolts": "thunderbolts",
        "Baron Zemo": "baron_zemo",
    },
    "fear_no_evil": {
        "Art Museum Heist": "art_museum_heist",
        "The Getaway": "the_getaway",
        "Protection Racket": "protection_racket",
        "The Raft Breakout": "the_raft_breakout",
        "Stop the Presses!": "stop_the_presses",
        "Kingpin": "kingpin",
    },
}

class GameServerNewGame(GameServerBase):

    async def new_debug(self, request: web.Request) -> web.Response:
        blocked = self.ArtworkSelectionResponse('scene', self.game.scene)
        if blocked is not None:
            return blocked
        self.game.Restart()
        return web.json_response({'result': "New game created"})

    async def new_game(self, request: web.Request) -> web.Response:
        data = request.rel_url.query.get('data', "")
        new_game = Json.LoadsAs(data, NewGameDescriptor)
        blocked = self.ArtworkSelectionResponse('new_game', new_game)
        if blocked is not None:
            return blocked
        try:
            CampaignSettings.UpdateForLaunch(new_game)
        except Exception as exc:
            # A local filesystem problem should not prevent the requested game
            # from launching, even though the campaign state could not persist.
            Log.Warn("CAMPAIGN_SETTINGS", f"Could not save campaign settings: {exc}")
        self.game.NewGame(new_game)
        return web.json_response({'result': "New game created"})

    async def retry_finished_game(self, request: web.Request) -> web.Response:
        # Reuse the existing restart flow, but only for the result being shown.
        try:
            data = await request.json()
            game_id = data.get('game_id')
        except Exception:
            return web.json_response({'error': 'Invalid game ID'}, status=400)
        game = self.game
        if type(game_id) is not int or game_id != game.session.game_id:
            return web.json_response({'error': '게임이 이미 변경되었습니다.'}, status=409)
        if (not game.world or not game.world.is_game_over
                or game.world.game_over.is_game_exit_or_undo
                or game.state.IsRunningNewGame()
                or self.controller_manager.replay.is_replay):
            return web.json_response({'error': '종료된 일반 게임에서만 다시 도전할 수 있습니다.'}, status=409)
        blocked = self.ArtworkSelectionResponse('scene', game.scene)
        if blocked is not None:
            return blocked
        game.Restart(-1)
        return web.json_response({'result': 'New game created', 'game_id': game.session.game_id})

    def _mobile_campaign_victory(self, game_id):
        game = self.game
        if (type(game_id) is not int or game_id != game.session.game_id
                or not game.world or not game.world.is_game_over
                or game.world.game_over.is_game_exit_or_undo
                or not game.world.game_over.players_won
                or game.state.IsRunningNewGame()
                or self.controller_manager.replay.is_replay
                or not game.scene or "mode_campaign" not in game.scene.rules
                or game.scene.campaign.campaign_id not in MOBILE_STAGES):
            return None
        campaign = game.scene.campaign
        names = MOBILE_STAGES[campaign.campaign_id]
        name = campaign.name
        if campaign.campaign_id == "fear_no_evil" and name != "Kingpin":
            villain, sep, name = name.partition(" / ")
            if villain not in {"Bullseye", "Electro", "Hammerhead", "Purple Man", "Typhoid Mary"} or not sep or name == "Kingpin":
                return None
        if name not in names:
            return None
        return names, name

    async def mobile_campaign_result(self, request: web.Request) -> web.Response:
        from dataclasses import asdict
        try:
            game_id = int(request.query.get("game_id", "")) if request.method == "GET" else (await request.json()).get("game_id")
        except Exception:
            return web.json_response({"error": "Invalid game ID"}, status=400)
        result = self._mobile_campaign_victory(game_id)
        if result is None:
            return web.json_response({"error": "No eligible campaign victory"}, status=409)
        names, name = result
        game = self.game
        campaign = game.scene.campaign
        cid = campaign.campaign_id
        stages = list(names.values())
        stage = names[name]
        try:
            log = dict(CampaignSettings.Load().get(cid, campaign.campaign_log))
            completed = set(log.get("_mobile_completed_stages", "").split(";"))
            if cid == "fear_no_evil":
                def available(title, key):
                    return (key not in completed and key != stage
                            and log.get(title + " Status") not in ("Completed", "Failed")
                            and not (log.get(title + " Progress", "").isdigit()
                                     and int(log[title + " Progress"]) >= 3))
                next_stage = "" if stage == "kingpin" else next(
                    (key for title, key in names.items() if available(title, key)), "")
            else:
                i = stages.index(stage)
                next_stage = stages[i+1] if i+1 < len(stages) else ""
            payload = {"campaign_id": cid, "stage": stage, "next_stage": next_stage, "expert": campaign.expert}
            if request.method == "GET":
                return web.json_response(payload)
            if stage not in completed:
                completed.add(stage)
                if cid == "fear_no_evil" and stage != "kingpin":
                    log[name + " Status"] = "Completed"
                    log[name + " Villain"] = campaign.name.split(" / ")[0]
                for player in game.world.const_players:
                    key = f"Player {player.player_id+1} Remaining hit points"
                    log[key] = str(max(0, int(player.GetIdentity().health))) if not player.is_eliminated else "0"
                log["_mobile_completed_stages"] = ";".join(stage for stage in stages if stage in completed)
                CampaignSettings.Update(cid, log)
            payload["heroes"] = [asdict(hero) for hero in game.scene.players]
        except Exception as exc:
            Log.Warn("CAMPAIGN_SETTINGS", f"Could not record campaign victory: {exc}")
            return web.json_response({"error": "캠페인 기록을 저장하지 못했습니다."}, status=500)
        return web.json_response(payload)

    async def save_campaign_settings(self, request: web.Request) -> web.Response:
        try:
            data = await request.json()
        except Exception:
            return web.json_response({'error': "Invalid JSON data"}, status=400)

        campaign_id = data.get('campaign_id', "") if isinstance(data, dict) else ""
        campaign_log = data.get('campaign_log', {}) if isinstance(data, dict) else {}
        if not isinstance(campaign_id, str) or not campaign_id:
            return web.json_response({'error': "No campaign selected"}, status=400)
        if not isinstance(campaign_log, dict):
            return web.json_response({'error': "Invalid campaign log"}, status=400)

        try:
            settings = CampaignSettings.Update(campaign_id, campaign_log)
        except Exception as exc:
            Log.Warn("CAMPAIGN_SETTINGS", f"Could not save campaign settings: {exc}")
            return web.json_response(
                {'error': "Could not save campaign settings"},
                status=500,
            )
        return web.json_response({
            'result': "Campaign settings saved",
            'settings': settings,
        })

    async def clear_campaign_settings(self, request: web.Request) -> web.Response:
        try:
            data = await request.json()
        except Exception:
            return web.json_response({'error': "Invalid JSON data"}, status=400)

        campaign_id = data.get('campaign_id', "") if isinstance(data, dict) else ""
        if not isinstance(campaign_id, str) or not campaign_id:
            return web.json_response({'error': "No campaign selected"}, status=400)

        try:
            settings = CampaignSettings.Clear(campaign_id)
        except Exception as exc:
            Log.Warn("CAMPAIGN_SETTINGS", f"Could not clear campaign settings: {exc}")
            return web.json_response(
                {'error': "Could not clear campaign settings"},
                status=500,
            )

        return web.json_response({
            'result': "Campaign settings cleared",
            'settings': settings,
        })

    async def load_replay(self, request: web.Request) -> web.Response:
        from game.scene.loader import SceneLoader
        blocked = self.ArtworkSelectionResponse('scene', SceneLoader.Load(request.rel_url.query_string))
        if blocked is not None:
            return blocked
        self.game.LoadReplay(request.rel_url.query_string)
        return web.json_response({'result': "New game created"})

    async def resume_replay(self, request: web.Request) -> web.Response:
        from game.scene.loader import SceneLoader
        blocked = self.ArtworkSelectionResponse('scene', SceneLoader.Load(request.rel_url.query_string))
        if blocked is not None:
            return blocked
        self.game.session.Load(request.rel_url.query_string, -1, "Load")
        self.controller_manager.OnNewGame()
        return web.json_response({'result': "Saved game loaded"})

    async def continue_replay(self, request: web.Request) -> web.Response:
        if not self.controller_manager.replay.IsReplayFinished():
            return web.json_response({'error': "The recording has not ended"}, status=409)
        if not self.game.world or self.game.world.is_game_over:
            return web.json_response({'error': "This game has already ended"}, status=409)
        self.controller_manager.replay.SetIsReplay(False)
        self.game.world.render.PresentForceNoWait()
        # Keep the waiting player so DoGetInput returns None and re-prompts.
        # Clearing asking_players here would consume an empty gameplay choice.
        self.device_manager.notify.ExitWait()
        return web.json_response({'result': "Continue playing"})

    async def mobile_save_slots(self, request: web.Request) -> web.Response:
        from pathlib import Path
        slots = []
        for slot in range(4):
            path = Path(f"save_{slot}.json")
            exists = path.is_file() and not path.is_symlink()
            slots.append({"slot": slot, "exists": exists,
                          "modified": path.stat().st_mtime if exists else 0})
        return web.json_response(slots, headers={"Cache-Control": "no-store"})

    async def mobile_save_slot(self, request: web.Request) -> web.Response:
        from pathlib import Path
        from game.scene.loader import SceneLoader
        try:
            data = await request.json()
            slot = data.get("slot")
            action = data.get("action")
            if type(slot) is not int or slot not in range(4) or action not in ("resume", "delete"):
                raise ValueError()
        except Exception:
            return web.json_response({"error": "Invalid slot or action"}, status=400)
        path = Path(f"save_{slot}.json")
        if not path.is_file() or path.is_symlink():
            return web.json_response({"error": "Save not found"}, status=404)
        if action == "delete":
            path.unlink()
        else:
            scene = SceneLoader.Load(str(path))
            blocked = self.ArtworkSelectionResponse('scene', scene)
            if blocked is not None:
                return blocked
            self.game.session.Load(str(path), -1, "Load")
            self.controller_manager.OnNewGame()
        return web.json_response({"result": "OK"})

    async def save_local(self, request: web.Request) -> web.Response:
        try:
            path = self.game.session.SaveReplay()
        except Exception as exc:
            return web.json_response({'error': f"Could not save replay: {exc}"}, status=500)
        return web.json_response({'path': path, 'result': "Replay saved"})

    async def load_replay_data(self, request: web.Request) -> web.Response:
        from game.scene.scene import Scene

        data = await request.json()
        replay_data = data.get('data', None)

        try:
            step = int(request.rel_url.query_string)
        except:
            step = None

        if replay_data is None:
            return web.json_response({'error': 'No data provided'}, status=400)

        # Process the replay_data as needed
        # Log.Print("Received replay data:", replay_data)

        scene = Json.LoadsAs(replay_data, Scene)
        blocked = self.ArtworkSelectionResponse('scene', scene)
        if blocked is not None:
            return blocked
        if step == 0:
            state = 'Replay'
        else:
            state = 'Load'
        self.game.session.LoadScene(scene, step, state)

        return web.json_response({'result': "New game created"})

    async def save_replay_data(self, request: web.Request) -> web.Response:
        data = Json.SaveString(self.game.session.ReplaySnapshot(), ignore_check_sum=False)
        compressed_data = Json.DumpGZip(data)
        self.device_manager.AddSize("Save", len(compressed_data))
        return web.Response(body=compressed_data, content_type='application/json', headers={'Content-Encoding': 'gzip'})

    def play_puzzle(self, puzzle: 'PuzzleData'):
        from game.scene.scene import Scene

        def get_cards_text(cards: List[str]) -> str:
            text = ",".join(f"'{x}'" for x in cards)
            return text

        puzzle_pre_command: List[str] = []

        def append_puzzle_command(command: str, cards: List[str]) -> None:
            text = get_cards_text(cards)
            if text:
                puzzle_pre_command.append(f"{command}({text})")

        append_puzzle_command("Puzzle.CreateEncounterDeck", puzzle.encounter_deck)
        append_puzzle_command("Puzzle.CreateEncounterDiscardPile", puzzle.encounter_discard_pile)
        append_puzzle_command("Puzzle.CreateHandCards", puzzle.players[0].hand_cards)
        append_puzzle_command("Puzzle.CreatePlayerDiscardPile", puzzle.players[0].player_discard_pile)
        append_puzzle_command("Puzzle.CreatePlayerDeck", puzzle.players[0].player_deck)
        append_puzzle_command("Puzzle.CreatePlayerAdditionalDeck", puzzle.players[0].set_aside)

        puzzle_data = {
            "version": puzzle.version,
            "metadata": {
                "seed": puzzle.seed,
                "comment": puzzle.comment,
                "cover": puzzle.cover,
                "is_puzzle": True
            },
            "campaign": {
                "version": puzzle.version,
                "name": "Villain",
                "villain": puzzle.villain,
                "expert": puzzle.expert,
                "schemes": puzzle.schemes,
                "set_aside": puzzle.set_aside,
                "encounters": [],
                "encounter_sets": [],
                "modular_sets": []
            },
            "players": [
                {
                    "version": puzzle.version,
                    "name": f"Player {index}",
                    "hero": puzzle.players[index].identities,
                    "hero_deck": [],
                    "obligations": [],
                    "nemesis_set": [],
                    "set_aside": puzzle.players[index].set_aside,
                    "player_deck": []
                }
                for index in range(len(puzzle.players))
            ],
            "puzzle": puzzle_pre_command + puzzle.puzzle_command,
        }

        scene = Json.LoadsAs(Json.Dumps(puzzle_data), Scene)
        scene.UpdateVersion()

        self.game.session.LoadScene(scene, None, 'Replay')
        self.controller_manager.skip.SetSkipTo(0)

    async def load_puzzle(self, request: web.Request) -> web.Response:
        puzzle = Json.LoadAs(request.rel_url.query_string, PuzzleData, check_sum="Warn")
        blocked = self.ArtworkSelectionResponse('puzzle', puzzle)
        if blocked is not None:
            return blocked
        self.play_puzzle(puzzle)
        return web.json_response({'result': "New game created"})

    async def new_puzzle_replay(self, request: web.Request) -> web.Response:
        from game.scene.scene import Scene

        scene = Json.LoadsAs(request.rel_url.query_string, Scene)
        scene.UpdateVersion()
        blocked = self.ArtworkSelectionResponse('scene', scene)
        if blocked is not None:
            return blocked

        self.game.session.LoadScene(scene, None, 'Replay')
        self.controller_manager.skip.SetSkipTo(0)
        return web.json_response({'result': "New game created"})

    async def new_puzzle(self, request: web.Request) -> web.Response:
        puzzle = Json.LoadsAs(request.rel_url.query_string, PuzzleData)
        blocked = self.ArtworkSelectionResponse('puzzle', puzzle)
        if blocked is not None:
            return blocked
        self.play_puzzle(puzzle)
        return web.json_response({'result': "New game created"})

    async def new_game_online(self, request: web.Request) -> web.Response:
        ip = request.query.get('ip')
        port = int(request.query.get('port', 2345))
        assert ip
        text = self.device_manager.AddOnlineSite(ip, port)
        return web.Response(text=text)

    async def new_game_lan(self, request: web.Request) -> web.Response:
        port = int(request.query.get('port', 2345))
        text = self.device_manager.AddLocalNetworkSite(port)
        return web.Response(text=text)

    @override
    def __init__(self) -> None:
        super().__init__()
        self.AddAwaitGetSecurity('/new', self.new_game)
        self.AddAwaitGetSecurity('/mobile_campaign_result', self.mobile_campaign_result)
        self.AddPostSecurity('/mobile_campaign_result', self.mobile_campaign_result)
        self.AddPostSecurity('/save_campaign_settings', self.save_campaign_settings)
        self.AddPostSecurity('/clear_campaign_settings', self.clear_campaign_settings)
        self.AddAwaitGetSecurity('/new_debug', self.new_debug)
        self.AddPostSecurity('/retry_finished_game', self.retry_finished_game)
        self.AddAwaitGetSecurity('/load_replay', self.load_replay)
        self.AddAwaitGetSecurity('/resume_replay', self.resume_replay)
        self.AddPostSecurity('/continue_replay', self.continue_replay)
        self.AddAwaitGetSecurity('/mobile_save_slots', self.mobile_save_slots)
        self.AddPostSecurity('/mobile_save_slot', self.mobile_save_slot)
        self.AddPostSecurity('/save_local', self.save_local)
        # Older cached clients used GET for this explicit save button.
        self.AddAwaitGetSecurity('/save_local', self.save_local)
        self.AddPostSecurity('/load_replay_data', self.load_replay_data)
        self.AddAwaitGetSecurity('/save_replay_data', self.save_replay_data)
        self.AddAwaitGetSecurity('/load_puzzle', self.load_puzzle)
        self.AddAwaitGetSecurity('/new_puzzle_replay', self.new_puzzle_replay)
        self.AddAwaitGetSecurity('/new_puzzle', self.new_puzzle)
        self.AddAwaitGetSecurity('/new_game_online', self.new_game_online)
        self.AddAwaitGetSecurity('/new_game_lan', self.new_game_lan)
