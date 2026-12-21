"""Mobile landscape UI regression with a real local Python game server."""
import os
import json
import re
import time
import unittest
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import quote
from playwright.sync_api import sync_playwright, expect

BASE = "http://127.0.0.1:2345"
OUT = Path(os.environ.get("MOBILE_TEST_OUTPUT", "test-results/mobile"))
OUT.mkdir(parents=True, exist_ok=True)
expect.set_options(timeout=20000)


class MobileRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        deadline = time.monotonic() + 120
        while True:
            try:
                with urlopen(BASE + "/get_version", timeout=2) as response:
                    cls.version = response.read().decode().strip()
                if cls.version:
                    break
            except Exception:
                pass
            if time.monotonic() > deadline:
                raise RuntimeError("Game server did not become ready; inspect server.log")
            time.sleep(1)
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def setUp(self):
        self.context = self.browser.new_context(
            viewport={"width": 915, "height": 412},
            screen={"width": 915, "height": 412},
            is_mobile=True, has_touch=True, device_scale_factor=2,
            user_agent="Mozilla/5.0 (Linux; Android 17; Mobile) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Mobile Safari/537.36 MarvelAndroid",
            locale="ko-KR",
        )
        self.context.tracing.start(screenshots=True, snapshots=True, sources=True)
        self.page = self.context.new_page()
        self.page.set_default_timeout(25000)
        self.errors = []
        self.console = []
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.page.on("console", lambda msg: self.console.append(f"{msg.type}: {msg.text}"))
        self.page.on("requestfailed", lambda request: self.console.append(f"requestfailed: {request.url} {request.failure}"))

    def tearDown(self):
        name = self._testMethodName
        try:
            self.page.screenshot(path=str(OUT / f"{name}.png"), timeout=8000, animations="disabled")
        except Exception as exc:
            self.console.append(f"screenshot failed: {exc}")
        try:
            self.context.tracing.stop(path=str(OUT / f"{name}.zip"))
        finally:
            (OUT / f"{name}.log").write_text("\n".join(self.console + self.errors), encoding="utf-8")
            self.context.close()

    def goto(self, path):
        sep = "&" if "?" in path else "?"
        # The version endpoint sets the real browser cookie; urllib's health
        # probe has no shared browser cookie jar.
        response = self.context.request.get(BASE + "/get_version")
        self.assertTrue(response.ok)
        self.page.goto(BASE + path + sep + "v=" + quote(self.version, safe=""))
        self.page.wait_for_function("navigator.maxTouchPoints > 0")

    def bounds(self, locator):
        expect(locator).to_be_visible()
        rect = locator.bounding_box()
        viewport = self.page.viewport_size
        self.assertIsNotNone(rect)
        self.assertGreater(rect["width"], 0)
        self.assertGreater(rect["height"], 0)
        self.assertGreaterEqual(rect["x"], -1)
        self.assertGreaterEqual(rect["y"], -1)
        self.assertLessEqual(rect["x"] + rect["width"], viewport["width"] + 1)
        self.assertLessEqual(rect["y"] + rect["height"], viewport["height"] + 1)

    def screenshot(self, label):
        self.page.screenshot(path=str(OUT / f"{self._testMethodName}-{label}.png"), animations="disabled")

    def open_setup(self):
        self.goto("/main")
        self.page.wait_for_function("document.querySelector('.brand-emblem').naturalWidth === 804")
        self.bounds(self.page.locator(".brand-emblem"))
        self.page.get_by_role("button", name="새 게임", exact=True).tap()
        self.page.wait_for_function("window.setupCatalogReady === true", timeout=90000)
        self.page.locator('#set-images > .set[data-package*="Core Set"]').first.tap()
        rhino = self.page.locator('#set-content button[data-caption="Rhino"][data-mode="일반"]').first
        expect(rhino).to_be_visible()
        rhino.tap()
        expect(self.page.locator(".ml-scenario-name")).to_have_text("Rhino")
        expect(self.page.locator(".ml-scenario-mode")).to_have_text("일반 모드")
        self.bounds(self.page.locator(".ml-footer .ml-primary"))
        return rhino

    def test_campaign_comic_pack(self):
        import io
        import zipfile
        from PIL import Image
        self.goto("/artwork")
        picker = self.page.locator("#comic-pack-file")
        status = self.page.locator("#comic-pack-status")
        expect(status).to_have_text("설치된 만화팩 없음")
        names = self.page.evaluate("window.MCComicPack.paths")
        self.assertEqual(len(set(names)), 88)
        image = io.BytesIO()
        Image.new("RGB", (32, 48), "teal").save(image, format="WEBP")
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w", zipfile.ZIP_STORED) as archive:
            for name in names:
                archive.writestr(name, image.getvalue())
        def install(content):
            picker.set_input_files({"name":"test.zip","mimeType":"application/zip","buffer":content})
        install(data.getvalue())
        expect(status).to_contain_text("설치 완료")
        install(data.getvalue()[:-30])
        expect(status).to_contain_text("설치 실패")
        self.goto("/main")
        self.page.get_by_role("button",name="캠페인",exact=True).tap()
        self.page.locator('#campaign-menu [data-stage="crossbones"]').tap()
        reader = self.page.locator("#ml-comics")
        expect(reader).to_be_visible(timeout=90000)
        img = reader.locator("img")
        expect(img).to_have_attribute("data-page","ch1_intro_01")
        img.evaluate("img => img.decode()")
        expect(reader.locator("select").last.locator("option")).to_have_count(1)
        reader.get_by_role("button", name="닫기", exact=True).tap()
        expect(reader).not_to_be_visible()
        self.page.locator("#ml-read").tap()
        expect(reader).to_be_visible()
        expect(reader.locator("select").first.locator("option")).to_have_count(10)
        reader.get_by_role("button", name="다음", exact=True).tap()
        expect(img).to_have_attribute("data-page","ch2_intro_01")
        img.evaluate("img => img.decode()")
        self.assertTrue(self.page.evaluate("window.MarvelSetup.back()"))
        expect(reader).not_to_be_visible()
        self.assertEqual(self.errors, [])

    def test_mobile_red_skull_campaign_entry_and_log(self):
        from urllib.parse import urlparse, parse_qs
        # Crossbones reveals an experimental weapon during setup; disable
        # the optional reveal pause so the engine can reach its first ask.
        self.context.add_cookies([{"name":"btn_pause_flip","value":"0","url":BASE}])
        self.goto("/main")
        initial = self.context.request.get(BASE + "/get_campaign_settings").json()
        self.assertNotIn("rise_of_red_skull", initial, "Do not overwrite a saved campaign")
        def clear_test_log():
            response = self.context.request.post(BASE + "/clear_campaign_settings", data={"campaign_id":"rise_of_red_skull"})
            self.assertEqual(response.status,200)
        # unittest cleanups run after context teardown; use try/finally here.
        try:
            self.page.get_by_role("button",name="캠페인",exact=True).tap()
            menu = self.page.locator("#campaign-menu")
            expect(menu).to_be_visible()
            expect(menu.locator("[data-stage]")).to_have_count(5)
            expect(menu.locator("#campaign-menu-status")).to_have_text("새 캠페인 · 저장된 기록지 없음")
            menu.locator('[data-stage="crossbones"]').tap()
            self.page.wait_for_function("""() => window.setupCatalogReady &&
                document.querySelector('#campaign_selector').value==='rise_of_red_skull' &&
                document.querySelector('#set-content button.click')?.value==='crossbones' &&
                !document.querySelector('.ml-footer .ml-primary').disabled
            """,timeout=90000)
            expect(self.page.locator(".ml-header h1")).to_contain_text("캠페인")
            expect(self.page.locator("#set-images > .set:visible")).to_have_count(1)
            self.page.locator(".ml-footer .ml-primary").tap()
            hero=self.page.locator(".ml-grid button.ml-tile:not([disabled])").filter(has_text=re.compile("Captain America",re.I)).first
            expect(hero).to_be_visible(timeout=90000)
            hero.tap()
            self.page.get_by_role("button",name="플레이어 1에 추가",exact=True).tap()
            self.page.locator(".ml-footer .ml-primary").tap()
            self.page.locator("#ml-campaign-log").tap()
            dialog=self.page.locator("#ml-advanced-dialog")
            expect(dialog).to_be_visible()
            expect(dialog.locator("#campaign_selector")).to_be_disabled()
            health=dialog.locator('input[data-key="Player 1 Remaining hit points"]')
            expect(health).to_be_visible()
            health.fill("11")
            with self.page.expect_response(lambda r: "/save_campaign_settings" in r.url and r.request.method=="POST") as saved:
                dialog.locator("#save_campaign_log_button").tap()
            self.assertEqual(saved.value.status,200)
            expect(dialog.locator("#campaign_log_save_status")).to_have_text("캠페인 기록지가 저장되었습니다.")
            self.assertEqual(self.context.request.get(BASE+"/get_campaign_settings").json()["rise_of_red_skull"]["Player 1 Remaining hit points"],"11")
            self.page.locator("#seed_div").fill("42")
            dialog.get_by_role("button",name="닫기 ×").tap()
            self.screenshot("campaign-ready")
            with self.page.expect_response(lambda r: "/new?data=" in r.url,timeout=90000) as started:
                self.page.locator(".ml-footer .ml-primary").tap()
            self.assertEqual(started.value.status,200)
            payload=json.loads(parse_qs(urlparse(started.value.url).query)["data"][0])
            self.assertEqual(json.loads(payload["campaign_json"])["campaign_id"],"rise_of_red_skull")
            self.assertEqual(payload["campaign_log"]["Player 1 Remaining hit points"],"11")
            try:
                self.page.wait_for_function("""() => window.Game?.world_descriptor?.area_villain.some(c=>c.is_face_up) &&
                    window.Game.asking_players.length>0""",timeout=90000)
            except Exception:
                print("Campaign setup stalled:",self.page.evaluate("""() => ({
                    phase:window.Game?.world_descriptor?.phase,paused:window.Game?.is_pause,
                    autoPause:window.ButtonSetting?.pause_when_reveal_or_boost,
                    prompt:window.Game?.world_descriptor?.prompt_last_text,
                    asking:window.Game?.asking_players
                })"""),flush=True)
                raise
            self.assertEqual(self.page.evaluate("window.ButtonSetting.pause_when_reveal_or_boost"),0)
            self.screenshot("campaign-crossbones")
            # A live, unfinished campaign must never be marked completed.
            game_id=self.page.evaluate("window.UI.last_game_id")
            rejected=self.context.request.post(BASE+"/mobile_campaign_result",data={"game_id":game_id})
            self.assertEqual(rejected.status,409)
            self.assertNotIn("_mobile_completed_stages",self.context.request.get(BASE+"/get_campaign_settings").json()["rise_of_red_skull"])
            self.assertEqual(self.errors,[])
        finally:
            clear_test_log()

    def test_home_menu_alignment(self):
        self.goto("/main")
        logo = self.page.locator(".brand-emblem")
        # Verify the real bundled PNG rather than the synthetic card cache.
        response = self.context.request.get(BASE + "/public/images/home/champions.png")
        self.assertTrue(response.ok)
        self.assertEqual(response.body(), (Path(__file__).resolve().parents[2] /
                         "public/images/home/champions.png").read_bytes())
        self.page.wait_for_function("""() => {
            const img = document.querySelector('.brand-emblem');
            return img.complete && img.naturalWidth === 804 && img.naturalHeight === 435;
        }""")
        self.bounds(logo)
        backdrop = Path(__file__).resolve().parents[2] / "public/images/home/doom.webp"
        if backdrop.exists():
            response = self.context.request.get(BASE + "/public/images/home/doom.webp")
            self.assertTrue(response.ok)
            self.assertEqual(response.body(), backdrop.read_bytes())
        self.assertEqual(self.page.locator("body").evaluate(
            "(el) => getComputedStyle(el).getPropertyValue('--mc-accent').trim()"), "#2e6b57")
        buttons = self.page.locator(".main .custom-btn")
        expect(buttons).to_have_count(9)
        for button in buttons.all():
            self.bounds(button)
            result = button.evaluate("""el => {
                const b = el.getBoundingClientRect();
                const s = el.querySelector('span').getBoundingClientRect();
                return [Math.abs((b.left+b.right-s.left-s.right)/2),
                        Math.abs((b.top+b.bottom-s.top-s.bottom)/2),
                        b.height];
            }""")
            self.assertLessEqual(result[0], 1)
            self.assertLessEqual(result[1], 1)
            self.assertGreaterEqual(result[2], 42)
        self.assertEqual(self.errors, [])
        self.screenshot("home-redesign")

    def test_mobile_native_landscape_art_and_keywords(self):
        self.start_game()
        self.page.evaluate("""async () => {
            const {CardImages}=await import('/public/js/module/card_images.js');
            // Use the live application's center reveal entry point, not an
            // imported animation module's mutable static state.
            const HoverCard=window.HoverCard;
            const make=(w,h)=>{
                const canvas=document.createElement('canvas');canvas.width=w;canvas.height=h;
                const ctx=canvas.getContext('2d');ctx.fillStyle='#c4a97e';ctx.fillRect(0,0,w,h);
                return canvas.toDataURL('image/png');
            };
            const art=make(194,140), portrait=make(140,194);
            const scheme=document.querySelector('#area-schemes-main .card:not(.hide):not(.facedown)');
            if(!scheme)throw new Error('No main scheme');
            const face=scheme.querySelector('.face');
            CardImages.setBackground(face,'--bg-image-true',art,true);
            const showCenter=(source)=>{
                const old=scheme.style.getPropertyValue('--bg-image-true');
                scheme.style.setProperty('--bg-image-true','url("'+source+'")');
                try {
                    HoverCard.center_preview.preview_container.classList.remove('display-none');
                    HoverCard.center_preview.set(scheme);
                } finally { scheme.style.setProperty('--bg-image-true',old); }
            };
            showCenter(art);
            const unit=document.querySelector('#area-villain .card:not(.hide)');
            const info=unit.querySelector('.info');
            const keyword=document.createElement('div');keyword.id='test-quickstrike';
            keyword.innerHTML='<span class="quickstrike hide-value">Quickstrike</span>';
            const counter=document.createElement('div');counter.id='test-keyword-counter';
            counter.innerHTML='<span>2x</span><span class="quickstrike counter">test</span>';
            info.append(keyword,counter);
            window.orientationTest={face,scheme,portrait,showPortrait:()=>showCenter(portrait)};
        }""")
        preview=self.page.locator("#image-preview-div-center .image-preview")
        expect(preview).to_have_attribute("data-art-orientation","landscape")
        self.page.wait_for_function("""() => {
            const {face,scheme}=window.orientationTest;
            const p=document.querySelector('#image-preview-div-center .image-preview');
            const art=getComputedStyle(face.querySelector('.image'),'::before');
            return face.dataset.artOrientation==='landscape' && art.transform==='none' &&
                p.getBoundingClientRect().width>p.getBoundingClientRect().height &&
                getComputedStyle(p).rotate==='0deg' &&
                getComputedStyle(document.getElementById('test-quickstrike')).display==='none' &&
                getComputedStyle(document.getElementById('test-keyword-counter')).display!=='none';
        }""")
        self.bounds(preview)
        self.screenshot("native-landscape-art")
        # Verify the real board thumbnail CSS in the processing lane and pile,
        # not just the large center preview or the final scheme area.
        result=self.page.evaluate("""async () => {
            const {MoveCard}=await import('/public/js/marvel/move-card.js');
            const original=window.orientationTest.scheme;
            const results=[];
            for(const zone of ['area-play','encounter-discard-pile-0']){
                const parent=document.getElementById(zone);
                const card=original.cloneNode(true);
                card.removeAttribute('id');card.removeAttribute('data-id');
                card.classList.remove('hide','facedown','peeking');
                card.classList.remove('type-main-scheme','type-player-side-scheme');
                card.classList.add('type-encounter-side-scheme');
                const face=card.querySelector('.face');
                parent.append(card);
                try {
                    const read=()=>{
                        const art=getComputedStyle(face.querySelector('.image'),'::before');
                        return {w:card.offsetWidth,h:card.offsetHeight,iw:parseFloat(art.width),ih:parseFloat(art.height),transform:art.transform};
                    };
                    face.dataset.artOrientation='landscape';
                    const native=read();
                    face.dataset.artOrientation='portrait';
                    const legacy=read();
                    let step=null;
                    if(zone==='area-play'){
                        const positions=[];
                        MoveCard.buildPlayAreaXList([card],positions);
                        step=positions[0];
                    }
                    card.classList.add('facedown');
                    const hidden=read();
                    results.push({zone,native,legacy,hidden,step});
                } finally {card.remove();}
            }
            return results;
        }""")
        for entry in result:
            native,legacy,hidden=entry["native"],entry["legacy"],entry["hidden"]
            self.assertGreater(native["w"],native["h"],entry["zone"])
            self.assertEqual(native["transform"],"none")
            self.assertAlmostEqual(native["iw"],native["w"],delta=2)
            self.assertAlmostEqual(native["ih"],native["h"],delta=2)
            self.assertNotEqual(legacy["transform"],"none")
            self.assertAlmostEqual(legacy["iw"],legacy["h"],delta=2)
            self.assertAlmostEqual(legacy["ih"],legacy["w"],delta=2)
            self.assertLess(hidden["w"],hidden["h"])
            if entry["step"] is not None:
                self.assertGreaterEqual(entry["step"],native["w"])
        self.page.evaluate("window.orientationTest.showPortrait()")
        expect(preview).to_have_attribute("data-art-orientation","portrait")
        self.page.wait_for_function("""() => {
            const p=document.querySelector('#image-preview-div-center .image-preview');
            return getComputedStyle(p).rotate==='90deg' &&
                p.getBoundingClientRect().width>p.getBoundingClientRect().height;
        }""")
        self.bounds(preview)
        self.assertEqual(self.errors, [])

    def test_mobile_dynamic_card_focus(self):
        self.start_game()
        result=self.page.evaluate("""async () => {
            const {MobileCardFocus}=await import('/public/js/marvel/mobile-card-focus.js');
            const {SelectStep}=await import('/public/js/marvel/select.js');
            const hand=document.getElementById('player-all-hand-cards');
            const card=hand.querySelector('.card:not(.hide)');
            if(!card) throw new Error('No visible hand card');
            const original=card.dataset.id;
            const step=SelectStep.getStep();
            const count=hand.dataset.focusCount;
            const button=document.getElementById('mobile-dynamic-card-focus');
            const scale=()=>Number(getComputedStyle(hand).getPropertyValue('--focus-hand-scale'))||1.22;
            SelectStep.restoreStep('card');
            MobileCardFocus.setPhase('Player 1 Turn');
            const player=scale(), phase=document.body.dataset.cardFocus;
            MobileCardFocus.setPhase('Enemy Activation');
            const villain=scale();
            const timing=[];
            for(const kind of ['Interrupt','ForcedInterrupt','Response','ForcedResponse']){
                MobileCardFocus.setTimingPrompt(kind);
                timing.push(scale());
            }
            MobileCardFocus.setTimingPrompt();
            const afterTiming=scale();
            SelectStep.restoreStep('cost');
            const cost=scale();
            button.click();
            const off=scale(), offPhase=document.body.dataset.cardFocus;
            button.click();
            MobileCardFocus.setPhase('Resolve Mulligans');
            SelectStep.restoreStep(step);
            return {player,phase,villain,timing,afterTiming,cost,off,offPhase,original,after:card.dataset.id,count};
        }""")
        self.assertEqual(result["phase"], "player")
        self.assertGreater(result["player"], result["villain"])
        self.assertGreater(result["cost"], result["villain"])
        self.assertTrue(all(x > result["villain"] for x in result["timing"]))
        self.assertEqual(result["afterTiming"], result["villain"])
        self.assertEqual(result["offPhase"], "off")
        self.assertEqual(result["off"], 1.22)
        self.assertEqual(result["original"], result["after"])
        self.assertEqual(self.errors, [])

    def test_mobile_neon_actionable_board_cards(self):
        self.start_game()
        result=self.page.evaluate("""async () => {
            const {MobileCardFocus:F}=await import('/public/js/marvel/mobile-card-focus.js');
            const nodes=[];
            const add=(id)=>{
                const e=document.createElement('div');
                e.className='card type-upgrade';
                e.style.cssText='transition:none!important;--x:500;--y:646';
                e.innerHTML='<div class="face control_player_0"><div class="image"><div class="info_pay"></div></div></div>';
                document.getElementById(id).append(e);nodes.push(e);return e;
            };
            const upgrade=add('player-all-area-hero'),support=add('player-all-supports'),ally=add('player-all-allies');
            const size=e=>{const m=new DOMMatrixReadOnly(getComputedStyle(e).transform);return Math.hypot(m.a,m.b)};
            const style=e=>getComputedStyle(e.querySelector('.info_pay'),'::after');
            const color=e=>getComputedStyle(e.querySelector('.image')).getPropertyValue('--color1').trim();
            try {
                F.setPhase('Enemy Activation',1);F.setTimingPrompt('Interrupt');
                const before=nodes.map(size);
                upgrade.classList.add('highlight-effect');
                support.classList.add('highlight-targets');
                ally.classList.add('highlight-pay');
                const after=nodes.map(size),colors=nodes.map(color),animations=nodes.map(e=>style(e).animationName);
                upgrade.classList.add('selected');
                const selected=size(upgrade),selectedColor=color(upgrade),selectedAnimation=style(upgrade).animationName;
                upgrade.classList.remove('selected','highlight-effect');
                const restored=size(upgrade);
                F.setTimingPrompt();
                return {before,after,colors,animations,selected,selectedColor,selectedAnimation,restored};
            } finally {nodes.forEach(e=>e.remove());F.setTimingPrompt();}
        }""")
        for before,after in zip(result["before"],result["after"]):
            self.assertGreater(after,before*1.10)
        self.assertEqual(result["colors"],["#39ff88","#ff496c","#32dfff"])
        self.assertEqual(result["animations"],["mobile-neon-breathe"]*3)
        self.assertGreater(result["selected"],result["after"][0])
        self.assertEqual(result["selectedColor"],"#ffe34d")
        self.assertEqual(result["selectedAnimation"],"none")
        self.assertAlmostEqual(result["restored"],result["before"][0],places=4)
        self.assertEqual(self.errors,[])

    def test_two_player_turn_focus_ratio(self):
        self.start_game()
        result = self.page.evaluate("""async () => {
            const {MobileCardFocus}=await import('/public/js/marvel/mobile-card-focus.js');
            const nodes=[];
            const add=(parent,owner,hero)=>{
                const el=document.createElement('div');
                el.className='card'+(hero?' has-mobile-hud':'');
                el.style.cssText='transition:none!important;--x:500;--y:646';
                el.innerHTML='<div class="face control_player_'+owner+'"></div>';
                parent.append(el);nodes.push(el);return el;
            };
            const board=document.getElementById('player-all-area-hero');
            const hand=document.getElementById('player-all-hand-cards');
            const h0=add(board,0,true),h1=add(board,1,true);
            const c0=add(hand,0,false),c1=add(hand,1,false);
            const size=el=>{
                const m=new DOMMatrixReadOnly(getComputedStyle(el).transform);
                return Math.hypot(m.a,m.b);
            };
            const read=()=>[h0,h1,c0,c1].map(size);
            try {
                MobileCardFocus.setPhase('Player 1 Turn',1);
                const solo=read();
                MobileCardFocus.setPhase('Player 1 Turn',2);
                const first=read();
                MobileCardFocus.setPhase('Player 2 Turn',2);
                const second=read();
                MobileCardFocus.setPhase('Player 1 Turn',3);
                const three=read();
                MobileCardFocus.setPhase('Enemy Activation',2);
                const villain=read();
                MobileCardFocus.syncAskingPlayers([0,1],true);
                MobileCardFocus.setPhase('Resolve Mulligans',2);
                MobileCardFocus.setPromptPlayer(0);
                const mulliganFirst=read();
                MobileCardFocus.syncAskingPlayers([1]);
                MobileCardFocus.setPromptPlayer(1);
                const mulliganSecond=read();
                MobileCardFocus.syncAskingPlayers([]);
                const mulliganDone=read();
                const doneOwner=document.body.dataset.focusPlayer??null;
                MobileCardFocus.setPhase('End Phase',2);
                MobileCardFocus.syncAskingPlayers([0,1]);
                MobileCardFocus.setPromptPlayer(0);
                const discardFirst=read();
                MobileCardFocus.syncAskingPlayers([1]);
                MobileCardFocus.setPromptPlayer(1);
                const discardSecond=read();
                MobileCardFocus.setPhase('Player Turn End',2);
                const turnEndDiscard=read();
                MobileCardFocus.syncAskingPlayers([]);
                const discardDone=read();
                const discardDoneOwner=document.body.dataset.focusPlayer??null;
                MobileCardFocus.setPhase('End Phase',1);
                MobileCardFocus.syncAskingPlayers([0]);
                const soloDiscard=read();
                const soloDiscardOwner=document.body.dataset.focusPlayer??null;
                return {solo,first,second,three,villain,mulliganFirst,mulliganSecond,mulliganDone,doneOwner,discardFirst,discardSecond,turnEndDiscard,discardDone,discardDoneOwner,soloDiscard,soloDiscardOwner};
            } finally {
                nodes.forEach(n=>n.remove());
                MobileCardFocus.syncAskingPlayers([],true);
                MobileCardFocus.setPhase('Resolve Mulligans',1);
            }
        }""")
        for first, second in [(0,1),(2,3)]:
            self.assertAlmostEqual(result["first"][first],result["solo"][first],places=5)
            self.assertAlmostEqual(result["first"][second],result["solo"][second]*.75,places=5)
            self.assertAlmostEqual(result["second"][first],result["solo"][first]*.75,places=5)
            self.assertAlmostEqual(result["second"][second],result["solo"][second],places=5)
            self.assertAlmostEqual(result["three"][first],result["three"][second],places=5)
            self.assertAlmostEqual(result["villain"][first],result["villain"][second],places=5)
            self.assertAlmostEqual(result["mulliganFirst"][first],result["first"][first],places=5)
            self.assertAlmostEqual(result["mulliganFirst"][second],result["first"][second],places=5)
            self.assertAlmostEqual(result["mulliganSecond"][first],result["second"][first],places=5)
            self.assertAlmostEqual(result["mulliganSecond"][second],result["second"][second],places=5)
            self.assertAlmostEqual(result["mulliganDone"][first],result["mulliganDone"][second],places=5)
            self.assertAlmostEqual(result["discardFirst"][first],result["first"][first],places=5)
            self.assertAlmostEqual(result["discardFirst"][second],result["first"][second],places=5)
            self.assertAlmostEqual(result["discardSecond"][first],result["second"][first],places=5)
            self.assertAlmostEqual(result["discardSecond"][second],result["second"][second],places=5)
            self.assertAlmostEqual(result["turnEndDiscard"][first],result["second"][first],places=5)
            self.assertAlmostEqual(result["turnEndDiscard"][second],result["second"][second],places=5)
            self.assertAlmostEqual(result["discardDone"][first],result["discardDone"][second],places=5)
            self.assertAlmostEqual(result["soloDiscard"][first],result["soloDiscard"][second],places=5)
        self.assertIsNone(result["doneOwner"])
        self.assertIsNone(result["discardDoneOwner"])
        self.assertIsNone(result["soloDiscardOwner"])
        self.assertEqual(self.errors, [])

    def test_two_player_temporary_focus(self):
        self.start_game()
        result = self.page.evaluate("""async () => {
            const {MobileCardFocus: F}=await import('/public/js/marvel/mobile-card-focus.js');
            const read=()=>document.body.dataset.focusPlayer??null;
            F.syncAskingPlayers([],true);
            F.setPhase('Player 1 Turn',2);
            const initial=read();
            F.syncAskingPlayers([1]);
            const interrupt=read();
            F.setPromptPlayer(1);
            const choice=read();
            F.syncAskingPlayers([]);
            const restored=read();
            F.toggleManualPlayer(1);
            const manual=read();
            F.toggleManualPlayer(1);
            const manualOff=read();
            F.toggleManualPlayer(1);
            F.setPhase('Player 2 Turn',2);
            const nextTurn=read();
            F.syncAskingPlayers([0,1]);
            F.setPromptPlayer(0);
            const simultaneous=read();
            F.syncAskingPlayers([]);
            F.setPhase('Enemy Activation',2);
            const villain=read();
            F.syncAskingPlayers([1]);
            F.setPromptPlayer(1);
            const defense=read(), phase=document.body.dataset.cardFocus;
            F.syncAskingPlayers([]);
            const afterDefense=read();
            F.setPhase('Player 1 Turn',1);
            F.syncAskingPlayers([0]);
            const solo=read();
            F.syncAskingPlayers([],true);
            F.setPhase('Resolve Mulligans',1);
            return {initial,interrupt,choice,restored,manual,manualOff,nextTurn,
                simultaneous,villain,defense,phase,afterDefense,solo};
        }""")
        self.assertEqual(result, {"initial":"0","interrupt":"1","choice":"1","restored":"0",
            "manual":"1","manualOff":"0","nextTurn":"1","simultaneous":"0","villain":None,
            "defense":"1","phase":"villain","afterDefense":None,"solo":None})
        self.assertEqual(self.errors, [])

    def test_mobile_ability_inspector(self):
        self.start_game()
        result=self.page.evaluate("""async () => {
            const {EffectDescriptor}=await import('/public/js/marvel/data.js');
            const {cardAbilityStatuses,renderAbilityInspector,appendAbilityReason}=await import('/public/js/marvel/mobile-ability-inspector.js');
            const {paymentSummary}=await import('/public/js/marvel/mobile-prompt.js');
            const opt=(name,reason,payment={},bind_id=100)=>new EffectDescriptor({
                id:1,name,bind_id,failure_reason:reason,target_num_range:[0,0],target_payment:payment
            });
            const paid={0:{cost:'3',payment:[{effect_id:21,res_text:'R'},{effect_id:22,res_text:'B'}],rule:[]}};
            const empty={0:{cost:'3',payment:[],rule:[]}};
            const options=[opt('Attack',''),opt('Recover','no cost target'),opt('Play','',paid),
                opt('Action','',empty),opt('Response','unknown internal callback'),opt('Attack','',{},101),opt('Cancel','')];
            const panel=document.createElement('section');
            const rows=cardAbilityStatuses(options,100,'card');
            renderAbilityInspector(panel,rows,true);
            const visible=panel.textContent;
            renderAbilityInspector(panel,[],false);
            const cleared=panel.hidden&&!panel.textContent;
            const b=document.createElement('button');appendAbilityReason(b,'check pay');
            return {states:rows.map(r=>r.state),details:rows.map(r=>r.detail),visible,cleared,
                ignored:cardAbilityStatuses(options,100,'cost').length,
                other:cardAbilityStatuses(options,101,'card').length,
                reason:b.textContent,unchanged:options[2].failure_reason,
                shortage:paymentSummary(options[2],2,['3'],false,false).context};
        }""")
        self.assertEqual(result["states"],["available","blocked","payment","blocked","blocked"])
        self.assertIn("자원 지불 단계",result["details"][2])
        self.assertIn("자원 후보가 없습니다",result["details"][3])
        self.assertNotIn("unknown internal callback",result["visible"])
        self.assertTrue(result["cleared"])
        self.assertEqual(result["ignored"],0)
        self.assertEqual(result["other"],1)
        self.assertIn("자원 지불 조건",result["reason"])
        self.assertEqual(result["unchanged"],"")
        self.assertEqual(result["shortage"],"선택 자원 1개 부족")
        self.assertEqual(self.errors,[])

    def test_mobile_printed_ability_conditions(self):
        self.start_game()
        result=self.page.evaluate("""async () => {
            const {printedConditions,renderAbilityInspector}=await import('/public/js/marvel/mobile-ability-inspector.js');
            const text='히어로 난입: 조우 덱에서 배반 카드가 공개될 때, 그 카드의 효과를 무효화합니다.';
            const hero=printedConditions(text,'Hero','Action');
            const alter=printedConditions(text,'AlterEgo','Action');
            const live=printedConditions(text,'Hero','Interrupt');
            const aunt=printedConditions('<b>Alter-Ego Action:</b> Exhaust Aunt May.','Hero','Action');
            const mixed=printedConditions('히어로 행동: 피해를 줍니다.<br>일상 행동: 카드 1장을 뽑습니다.','Hero','Action');
            const unknown=printedConditions('다른 카드의 난입: 효과를 참조합니다.','Hero','Action');
            const box=document.createElement('section');
            renderAbilityInspector(box,[],true,alter);
            const shown=box.textContent;
            renderAbilityInspector(box,[],false,alter);
            return {hero,alter,live,aunt,mixed,unknown,shown,cleared:box.hidden&&!box.textContent};
        }""")
        self.assertIn("발동 시점 대기",result["hero"][0]["detail"])
        self.assertIn("현재 일상 형태",result["alter"][0]["detail"])
        self.assertIn("히어로 형태 필요",result["alter"][0]["detail"])
        self.assertNotIn("발동 시점 대기",result["live"][0]["detail"])
        self.assertIn("일상 형태 필요",result["aunt"][0]["detail"])
        self.assertEqual(len(result["mixed"]),1)
        self.assertEqual(result["unknown"],[])
        self.assertIn("카드 문구 기준",result["shown"])
        self.assertTrue(result["cleared"])
        self.assertEqual(self.errors,[])

    def test_mobile_comic_damage_effect(self):
        self.start_game()
        self.wait_hand_images()
        result=self.page.evaluate("""async version => {
            const {ComicDamageCursor,ComicWorldTracker,comicHitLabel,showComicHit}=await import('/public/js/marvel/mobile-comic-hit.js?v='+version);
            const cursor=new ComicDamageCursor();
            const hit={render_id:67,target_id:54,amount:8};
            const next={render_id:110,target_id:1,amount:2};
            const initial=cursor.consume(65,[]);
            const skipped=cursor.consume(71,[hit,hit]);
            const duplicate=cursor.consume(71,[hit]);
            const enemy=cursor.consume(116,[hit,next]);
            const rewind=cursor.consume(64,[hit]);
            const replay=cursor.consume(65,[]);
            cursor.reset();
            const baseline=cursor.consume(119,[hit,next]);
            const tracker=new ComicWorldTracker();
            const world=(r,hp,event='',stream=[])=>({render_id:r,event_name:event,active_card_ids:[54],
                recent_damage:stream,area_villain:[{id:54,card_id:'01113',card_type:'EncounterVillain',is_face_up:true,info:{health:hp}}],players:[]});
            tracker.consume(world(65,12,'WhenUnitWouldTakeDamage'));
            const pending=tracker.consume(world(66,12,'WhenUnitLossHealth'));
            const fallbackHit=tracker.consume(world(67,4,'AfterUnitLossHealth'));
            const late=tracker.consume(world(68,4,'',[hit]));
            tracker.consume(world(69,4,'WhenUnitWouldTakeDamage'));
            const prevented=tracker.consume(world(70,4,'AfterDamageBePrevented'));
            const healed=tracker.consume(world(71,6,'AfterUnitHealHealth'));
            const rewound=tracker.consume(world(61,12,''));
            const card=[...document.querySelectorAll('#area-villain .card[data-id]')].find(c=>!c.classList.contains('hide')&&c.getBoundingClientRect().width>0);
            if(!card)throw new Error('Missing visible villain');
            const labels=[0,1,2,3,4,5,8].map(comicHitLabel);
            for(const n of [2,4,8])showComicHit(card,n);
            const all=[...document.querySelectorAll('.mobile-comic-hit')].map(n=>({
                label:n.querySelector('text').textContent,damage:n.dataset.damage,
                pointer:getComputedStyle(n).pointerEvents,z:getComputedStyle(n).zIndex,
                width:n.getBoundingClientRect().width}));
            const zero=showComicHit(card,0)===null;
            const fallback=!!showComicHit(null,8,card.getBoundingClientRect());
            // Stable viewport-space fixtures avoid transformed scene geometry
            // and transient animation transforms when checking the anchor.
            const vw=document.documentElement.clientWidth, vh=document.documentElement.clientHeight;
            const fixture=new DOMRect(vw/2-100,vh/2,100,120);
            const geometry=(r,n)=>{
                const hit=showComicHit(null,n,r);
                if(!hit)throw new Error('Missing fixture hit');
                const x=parseFloat(hit.style.left),y=parseFloat(hit.style.top);
                const w=parseFloat(hit.style.width),h=parseFloat(hit.style.height);
                hit.remove();
                return {x,y,w,h};
            };
            const tiers=[2,4,8].map(n=>geometry(fixture,n));
            const edge=geometry(new DOMRect(vw-40,0,40,70),8);
            const upperRight=tiers.every(p=>p.x>fixture.right && p.y>=fixture.top &&
                p.y<fixture.top+fixture.height/2 && p.x-p.w/2<fixture.right);
            const edgeSafe=edge.x-edge.w/2>=0 && edge.x+edge.w/2<=vw &&
                edge.y-edge.h/2>=0 && edge.y+edge.h/2<=vh;
            const tierSizes=tiers[0].w<tiers[1].w && tiers[1].w<tiers[2].w;
            await new Promise(r=>setTimeout(r,1200));
            return {labels,initial,skipped,duplicate,enemy,rewind,replay,baseline,all,zero,fallback,pending,fallbackHit,late,prevented,healed,rewound,
                upperRight,edgeSafe,tierSizes,cleaned:document.querySelectorAll('.mobile-comic-hit').length};
        }""",self.version)
        self.assertEqual(result["labels"],["","POW!","POW!","BAM!","BAM!","KA-BOOM!","KA-BOOM!"])
        self.assertEqual(result["skipped"],[{"render_id":67,"target_id":54,"amount":8}])
        self.assertEqual(result["enemy"],[{"render_id":110,"target_id":1,"amount":2}])
        self.assertEqual(result["fallbackHit"],[{"render_id":67,"target_id":54,"amount":8,"source":"health"}])
        for key in ["pending","late","prevented","healed","rewound"]:
            self.assertEqual(result[key],[])
        for key in ["initial","duplicate","rewind","replay","baseline"]:
            self.assertEqual(result[key],[])
        self.assertEqual([x["label"] for x in result["all"]],["POW!","BAM!","KA-BOOM!"])
        self.assertTrue(all(x["pointer"]=="none" and x["z"]=="1000" and x["width"]>0 for x in result["all"]))
        self.assertTrue(result["zero"])
        self.assertTrue(result["fallback"])
        self.assertTrue(result["upperRight"])
        self.assertTrue(result["edgeSafe"])
        self.assertTrue(result["tierSizes"])
        self.assertEqual(result["cleaned"],0)
        self.assertEqual(self.errors,[])

    def test_mobile_comic_real_attack(self):
        self.start_game()
        self.wait_hand_images()
        # Observe the live production overlay, not a direct showComicHit call.
        self.page.evaluate("""() => {
            window.__realComicHits=[];
            new MutationObserver(records=>{
                for(const r of records)for(const n of r.addedNodes)
                    if(n instanceof HTMLElement && n.classList.contains('mobile-comic-hit'))
                        window.__realComicHits.push({amount:Number(n.dataset.damage),text:n.textContent});
            }).observe(document.body,{childList:true});
        }""")
        # Submit the actual legal mulligan option with no discarded cards.
        self.page.wait_for_function("""() => window.Effect?.response_json_ask?.options?.some(o=>
            !o.failure_reason && o.target_num_range[0]===0)""")
        def submit(option):
            response=self.page.evaluate("""async option => {
                const response=await fetch('/post?p=0&show_deck_during_full_search=0',{
                    method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},
                    body:JSON.stringify({id:option.choice_id||option.id,targets:option.targets||[],resources:[]})});
                return response.status;
            }""",option)
            self.assertEqual(response,200)
        mulligan=self.page.evaluate("""() => {
            const o=window.Effect.response_json_ask.options.find(x=>!x.failure_reason&&x.target_num_range[0]===0);
            return {id:o.id,choice_id:o.choice_id};
        }""")
        submit(mulligan)
        self.page.wait_for_function("""() => window.Effect?.response_json_ask?.event_name==='WhenPlayerInTurn' &&
            window.Effect.response_json_ask.options.some(o=>o.name==='Change_Form'&&!o.failure_reason)""",timeout=90000)
        change=self.page.evaluate("""() => {
            const o=window.Effect.response_json_ask.options.find(x=>x.name==='Change_Form'&&!x.failure_reason);
            return {id:o.id,choice_id:o.choice_id};
        }""")
        submit(change)
        # Effect.GetDisplayName emits "Attack" for the internal ATK function.
        # Require the hero face, not a stale alter-ego choice from the prior ask.
        try:
            self.page.wait_for_function("""() => window.Game?.world_descriptor?.players[0]?.area_hero.some(c=>c.card_type==='Hero'&&c.is_face_up) &&
                window.Effect?.response_json_ask?.event_name==='WhenPlayerInTurn' &&
                window.Effect.response_json_ask.options.some(o=>o.name==='Attack'&&!o.failure_reason&&o.all_legal_targets.length)""",timeout=90000)
        except Exception:
            print("Live attack prompt:",self.page.evaluate("""() => ({
                event:window.Effect?.response_json_ask?.event_name,
                options:window.Effect?.response_json_ask?.options?.map(o=>({name:o.name,bind:o.bind_id,reason:o.failure_reason,targets:o.all_legal_targets})),
                hero:window.Game?.world_descriptor?.players[0]?.area_hero?.map(c=>({id:c.object_id,type:c.card_type,face:c.is_face_up})),
                render:window.Game?.world_descriptor?.render_id
            })"""),flush=True)
            raise
        attack=self.page.evaluate("""() => {
            const villain=window.Game.world_descriptor.area_villain.find(c=>c.card_type==='EncounterVillain'&&c.is_face_up);
            const hero=window.Game.world_descriptor.players[0].area_hero.find(c=>c.card_type==='Hero'&&c.is_face_up);
            const o=window.Effect.response_json_ask.options.find(x=>x.name==='Attack'&&!x.failure_reason&&
                x.bind_id===hero.object_id&&x.all_legal_targets.includes(villain.object_id));
            if(!o)throw new Error('No legal hero attack against Rhino');
            return {id:o.id,choice_id:o.choice_id,targets:[villain.object_id],health:villain.info.health,amount:hero.info.attack};
        }""")
        submit(attack)
        try:
            self.page.wait_for_function("""a => window.Game.world_descriptor.area_villain.some(c=>
                c.object_id===a.targets[0]&&c.info.health===a.health-a.amount) &&
                window.__realComicHits.some(h=>h.amount===a.amount)""",arg=attack,timeout=90000)
        except Exception:
            print("Live attack result:",self.page.evaluate("""async a => {
                const raw=await fetch('/get_world?p=0').then(r=>r.json());
                return {expected:a,render:raw.render_id,event:raw.event_name,
                    stream:raw.recent_damage,actual:raw.area_villain?.map(c=>({id:c.id,health:c.info?.health})),
                    hits:window.__realComicHits};
            }""",attack),flush=True)
            raise
        self.assertTrue(self.page.evaluate("""a => window.__realComicHits.some(h=>h.amount===a.amount&&
            h.text===(a.amount>=5?'KA-BOOM!':a.amount>=3?'BAM!':'POW!'))""",attack))
        self.assertEqual(self.errors,[])

    def test_mobile_bounded_round_runner(self):
        """Deterministic UI-only driver: finish two rounds, not a win-rate bot."""
        # Auto Pause lives in the history tools, not the settings dialog.
        # Start this deterministic test with its persisted preference off.
        self.context.add_cookies([{"name":"btn_pause_flip","value":"0","url":BASE}])
        self.start_game()
        self.wait_hand_images()
        self.assertEqual(self.page.evaluate("window.ButtonSetting.pause_when_reveal_or_boost"),0)

        # Read legal choices and rendered state; every action below uses a
        # Playwright touchscreen tap. Never submit game input via fetch.
        decide = """previous => {
            const g=window.Game, e=window.Effect, w=g?.world_descriptor;
            if(!w || !e || window.Button?.is_posting) return false;
            const ask=e.response_json_ask, step=document.body.dataset.selectionStep;
            const options=(ask?.options??[]).filter(o=>!o.failure_reason&&o.name!=='Cancel');
            const selected=e.select_effect_obj;
            const visible=n=>!!n && !n.disabled && !n.classList.contains('disable') &&
                n.getBoundingClientRect().width>0 && n.getBoundingClientRect().height>0 &&
                getComputedStyle(n).visibility!=='hidden' && getComputedStyle(n).display!=='none';
            const state={round:w.round_id,render:w.render_id,stepId:g.current_step_id,
                phase:w.phase,event:ask?.event_name,step,options:options.map(o=>({name:o.name,bind:o.bind_id})),
                effect:selected?.id,targets:selected?.selected_targets??[],resources:selected?.resources??[]};
            const key=JSON.stringify(state);
            if(key===previous) return false;
            if(g.is_pause)return false;
            if(g.game_over || w.prompt_last_text?.startsWith('\\n--- Game Over ---'))
                return {key,state,action:'game-over'};
            if(w.round_id>=3 && ask?.event_name==='WhenPlayerInTurn' && g.asking_players.length)
                return {key,state,action:'done'};
            if(!g.asking_players.length || !options.length && step!=='card' || g.is_lost_connect) return false;
            const end=document.getElementById('btn-end'),ok=document.getElementById('btn-ok');
            const pick=(selector)=>[...document.querySelectorAll(selector)].find(visible);
            const modal=document.querySelector('dialog[open]');
            const click=n=>{
                if(!visible(n))return false;
                if(modal && !modal.contains(n))return false;
                const r=n.getBoundingClientRect();
                // Fanned hand cards can overlap: choose an actually hittable
                // point rather than force-clicking through a different card.
                for(const [fx,fy] of [[.5,.5],[.2,.3],[.8,.3],[.5,.15],[.2,.7],[.8,.7]]) {
                    const x=r.left+r.width*fx,y=r.top+r.height*fy;
                    if(x<0||y<0||x>=innerWidth||y>=innerHeight)continue;
                    const hit=document.elementFromPoint(x,y);
                    if(hit&&(hit===n||n.contains(hit))){
                        const card=n.classList.contains('card');
                        const selector=card?'#scene .card[data-id="'+Number(n.dataset.id)+'"]:not(.hide)':null;
                        return {key,state,action:'tap',x,y,selector,
                            targetId:card?Number(n.dataset.id):null,
                            label:n.textContent?.trim().slice(0,80)||n.dataset.id||n.id};
                    }
                }
                return false;
            };
            const byId=(id,cls='')=>pick('#scene .card[data-id="'+Number(id)+'"]:not(.hide)'+cls);
            const hero=w.players[0]?.area_hero.find(c=>c.is_face_up);
            const prefer=o=>{
                if(ask?.event_name==='WhenPlayerInTurn' && o.bind_id===hero?.object_id){
                    if(hero.card_type==='AlterEgo'&&o.name==='Change_Form')return 0;
                    if(hero.card_type==='Hero'&&o.name==='Thwart')return 1;
                    if(hero.card_type==='Hero'&&o.name==='Attack')return 2;
                }
                if(ask?.event_name==='WhenUnitBeingAttack'&&o.name==='Defense'&&o.bind_id===hero?.object_id)return 0;
                return 100;
            };
            if(step==='card'){
                const preferred=options.filter(o=>prefer(o)<100).sort((a,b)=>prefer(a)-prefer(b));
                for(const o of preferred){const a=click(byId(o.bind_id));if(a)return a;}
                if(e.show_cancel && !end?.classList.contains('forced_action')){const a=click(end);if(a)return a;}
                for(const o of options){const a=click(byId(o.bind_id));if(a)return a;}
                return false;
            }
            if(step==='effect'){
                const originals=[...document.querySelectorAll('#option-buttons > button')];
                const ranked=originals.map((n,i)=>({n,i,o:JSON.parse(n.dataset.json_str||'{}')}))
                    .filter(v=>!v.n.disabled&&!v.n.classList.contains('disable'))
                    .sort((a,b)=>prefer(a.o)-prefer(b.o));
                for(const v of ranked){
                    const n=modal?.id==='mobile-ability-choice-dialog'?modal.querySelectorAll('.mac-option')[v.i]:v.n;
                    const a=click(n);if(a)return a;
                }
                return false;
            }
            if(step==='target'){
                if(visible(ok)){const a=click(ok);if(a)return a;}
                for(const id of selected?.all_legal_targets??[]){
                    if((selected.selected_targets??[]).includes(id))continue;
                    const a=click(byId(id,'.highlight-targets:not(.selected)'));if(a)return a;
                }
            }
            if(step==='cost'){
                if(visible(ok)){const a=click(ok);if(a)return a;}
                for(const n of document.querySelectorAll('.card.highlight-pay:not(.selected):not(.hide)')){
                    const a=click(n);if(a)return a;
                }
            }
            return false;
        }"""
        trace = []
        previous = None
        same_state_attempts = 0
        deadline = time.monotonic() + 240
        try:
            for _ in range(100):
                remaining = deadline - time.monotonic()
                self.assertGreater(remaining, 0, "Round runner exceeded its time budget")
                # A render can rearrange hand cards between the hit test and
                # the tap. Require progress but allow a bounded retry when the
                # same prompt remains, without ever bypassing the UI.
                try:
                    handle = self.page.wait_for_function(decide, arg=previous, timeout=min(5000, int(remaining*1000)))
                except Exception:
                    if previous is None or same_state_attempts >= 3:
                        print("Round runner stalled:",self.page.evaluate("""() => ({
                            step:document.body.dataset.selectionStep,paused:window.Game?.is_pause,
                            asking:window.Game?.asking_players,options:window.Effect?.response_json_ask?.options,
                            selected:window.Effect?.select_effect_obj?.selected_targets,
                            prompt:window.Game?.world_descriptor?.prompt_last_text
                        })"""),"Recent taps:",trace[-5:],flush=True)
                        raise
                    same_state_attempts += 1
                    handle = self.page.wait_for_function(decide, arg=None, timeout=min(10000, int(remaining*1000)))
                action = handle.json_value()
                handle.dispose()
                if action["key"] != previous:
                    same_state_attempts = 0
                trace.append(action)
                if action["action"] == "done":
                    break
                self.assertNotEqual(action["action"], "game-over", "Game ended before two rounds completed")
                previous = action["key"]
                if action.get("selector") and action["state"]["step"] == "target":
                    # The real hand selection test uses locator.tap(), which
                    # waits for stable geometry and dispatches touch events.
                    target = self.page.locator(action["selector"]+".highlight-targets:not(.selected)").first
                    target.tap(timeout=10000)
                else:
                    self.page.touchscreen.tap(action["x"], action["y"])
            else:
                self.fail("Round runner exceeded its action budget")
            self.assertGreaterEqual(trace[-1]["state"]["round"], 3)
            self.assertEqual(trace[-1]["action"], "done")
            self.assertEqual(self.errors, [])
            self.screenshot("round-runner-complete")
        finally:
            (OUT / "round-runner-actions.json").write_text(json.dumps(trace,ensure_ascii=False,indent=2),encoding="utf-8")

    def test_mobile_live_mulligan_save_resume_and_end_turn(self):
        """Play through real UI controls and verify the actual saved game."""
        fixture = Path(__file__).resolve().parents[2] / "save_0.json"
        self.assertFalse(fixture.exists(), "Do not overwrite an existing quick save")
        self.addCleanup(lambda: fixture.unlink(missing_ok=True))
        self.start_game()
        self.wait_hand_images()

        # Exercise a real touch selection, not a synthetic DOM click or POST.
        card = self.page.locator("#player-all-hand-cards .card.highlight-targets:not(.hide)").first
        expect(card).to_be_visible()
        discarded = int(card.get_attribute("data-id"))
        card.tap()
        expect(card).to_have_class(re.compile(r"\bselected\b"))
        ok = self.page.locator("#btn-ok")
        expect(ok).to_be_enabled()
        with self.page.expect_response(lambda r: "/post?" in r.url and r.request.method == "POST", timeout=30000) as sent:
            ok.tap()
        self.assertEqual(sent.value.status, 200)
        self.assertIn(discarded, json.loads(sent.value.request.post_data)["targets"])
        self.page.wait_for_function("""() =>
            window.Effect?.response_json_ask?.event_name === 'WhenPlayerInTurn' &&
            document.body.dataset.selectionStep === 'card'
        """, timeout=90000)

        snapshot = """() => {
            const w=window.Game.world_descriptor;
            const cards=xs=>(xs??[]).filter(c=>c.is_face_up).map(c=>({
                id:c.card_id,type:c.card_type,health:c.info?.health??null
            })).sort((a,b)=>a.id.localeCompare(b.id));
            return {hero:cards(w.players[0].area_hero),villain:cards(w.area_villain),
                event:window.Effect.response_json_ask.event_name,
                step:window.Game.current_step_id};
        }"""
        before = self.page.evaluate(snapshot)
        self.screenshot("after-real-mulligan")

        # Save through the existing UI, wait for the real backend write.
        self.page.locator("#right-side-bar-handle").tap()
        settings = self.page.locator("#mobile-settings-dialog")
        expect(settings).to_be_visible()
        with self.page.expect_response(lambda r: "/debug?" in r.url and "save_0.json" in r.url, timeout=30000) as saved:
            settings.get_by_role("button", name="빠른 저장", exact=True).tap()
        self.assertEqual(saved.value.status, 200)
        self.assertGreater(fixture.stat().st_size, 0)
        expect(settings).to_be_hidden()

        # Reopen the launcher in a newly loaded page and resume via the save list.
        self.goto("/main")
        self.page.get_by_role("button", name="저장 게임", exact=True).tap()
        row = self.page.locator("#save-list > div").filter(has_text="빠른 저장")
        resume = row.get_by_role("button", name="이어하기", exact=True)
        expect(resume).to_be_enabled()
        with self.page.expect_response(lambda r: "/mobile_save_slot" in r.url and r.request.method == "POST", timeout=30000) as loaded:
            resume.tap()
        self.assertEqual(loaded.value.status, 200)
        self.page.wait_for_function("""() =>
            window.Game?.world_descriptor && window.Game.asking_players.length > 0 &&
            window.Effect?.response_json_ask?.event_name === 'WhenPlayerInTurn' &&
            document.body.dataset.selectionStep === 'card'
        """, timeout=90000)
        self.assertEqual(self.page.evaluate(snapshot), before)
        self.screenshot("resumed-real-save")

        # The restored game must accept another genuine UI action.
        end = self.page.locator("#btn-end")
        expect(end).to_be_enabled()
        with self.page.expect_response(lambda r: "/post?" in r.url and r.request.method == "POST", timeout=30000) as ended:
            end.tap()
        self.assertEqual(ended.value.status, 200)
        self.page.wait_for_function(
            "(step) => window.Game.current_step_id > step", arg=before["step"], timeout=90000)
        self.screenshot("after-resumed-turn")

        # Delete the actual save through the confirmation UI, not a fixture.
        self.goto("/main")
        self.page.get_by_role("button", name="저장 게임", exact=True).tap()
        delete = self.page.locator("#save-list > div").filter(has_text="빠른 저장").get_by_role("button",name="삭제",exact=True)
        expect(delete).to_be_enabled()
        delete.tap()
        self.page.locator("#save-delete-cancel").tap()
        self.assertTrue(fixture.exists())
        delete.tap()
        self.page.locator("#save-delete-apply").tap()
        expect(self.page.locator("#save-status")).to_have_text("저장 게임을 삭제했습니다.")
        self.assertFalse(fixture.exists())
        self.assertEqual(self.errors, [])

    def test_mobile_discard_confirmation_visibility(self):
        self.start_game()
        self.wait_hand_images()
        # The server appends ?v= to every module import. An unversioned
        # dynamic import of Effect creates a second class with independent
        # static state; SelectStep's dependencies still use the live version.
        result=self.page.evaluate("""async version => {
            const suffix='?v='+version;
            const {Effect}=await import('/public/js/marvel/effect.js'+suffix);
            const {EffectDescriptor}=await import('/public/js/marvel/data.js'+suffix);
            const {SelectStep}=await import('/public/js/marvel/select.js'+suffix);
            const {BtnOk}=await import('/public/js/marvel/btn_ok.js'+suffix);
            if(Effect!==window.Effect)throw new Error('Discard test must use the live Effect instance');
            const ids=[...document.querySelectorAll('#player-all-hand-cards > .card:not(.hide)[data-id]')]
                .map(c=>Number(c.dataset.id)).slice(0,3);
            if(ids.length!==3)throw new Error('Need three hand cards for discard regression');
            const before=Effect.select_effect_obj,step=SelectStep.getStep();
            const ok=BtnOk.btn_ok_div,end=BtnOk.btn_end_div;
            const read=()=>({visible:ok.getBoundingClientRect().width>0&&getComputedStyle(ok).visibility==='visible',
                disabled:ok.disabled,label:ok.textContent.trim(),cancelDisabled:end.disabled});
            try {
                Effect.select_effect_obj=new EffectDescriptor({id:999999,name:'End_Phase',
                    bind_id:ids[0],failure_reason:'',target_num_range:[2,3],all_legal_targets:ids,select_rule:''});
                const states=[];
                for(const n of [0,1,2,3,1]){
                    Effect.select_effect_obj.selected_targets=ids.slice(0,n);
                    SelectStep.setTargets(true);
                    states.push(read());
                }
                Effect.select_effect_obj=new EffectDescriptor({id:999999,name:'End_Phase',
                    bind_id:ids[0],failure_reason:'',target_num_range:[0,3],all_legal_targets:ids,select_rule:''});
                SelectStep.setTargets(true);
                const optionalZero=read();
                Effect.select_effect_obj.selected_targets=ids.slice(0,1);
                SelectStep.setTargets(true);
                const optionalOne=read();
                Effect.select_effect_obj.selected_targets=[];
                SelectStep.setTargets(true);
                const optionalZeroAgain=read();
                SelectStep.setCard();
                const cardStep=read();
                return {states,optionalZero,optionalOne,optionalZeroAgain,cardStep};
            } finally {
                Effect.select_effect_obj=before;
                if(step==='target')SelectStep.setTargets(before.target_num_range[1]>0);
                else if(step==='cost')SelectStep.setCost(true);
                else if(step==='effect')SelectStep.setEffect();
                else SelectStep.setCard();
                Effect.updateHighLight();
            }
        }""", self.version)
        self.assertEqual([s["visible"] for s in result["states"]],[True]*5)
        self.assertEqual([s["disabled"] for s in result["states"]],[True,True,False,False,True])
        self.assertTrue(all(s["label"] for s in result["states"]))
        self.assertTrue(all(s["cancelDisabled"] for s in result["states"]))
        for key in ["optionalZero","optionalOne","optionalZeroAgain"]:
            self.assertTrue(result[key]["visible"])
            self.assertFalse(result[key]["disabled"])
            self.assertFalse(result[key]["cancelDisabled"])
        self.assertFalse(result["cardStep"]["visible"])
        self.assertEqual(self.errors,[])

    def test_mobile_long_ability_choices(self):
        self.start_game()
        self.page.evaluate("""async () => {
            const {MobileAbilityChoices}=await import('/public/js/marvel/mobile-ability-choices.js');
            const {SelectStep}=await import('/public/js/marvel/select.js');
            const source=document.getElementById('option-buttons');
            window.choiceTest={clicks:0,cancels:0};
            window.choiceTest.render=(labels,optional=false)=>{
                SelectStep.restoreStep('effect');
                source.replaceChildren();
                for(const [i,label] of labels.entries()){
                    const b=document.createElement('button');b.className='button';b.textContent=label;
                    if(i===1 && label==='사용 불가') b.classList.add('disable');
                    b.onclick=()=>{window.choiceTest.clicks++;b.classList.add('clicked');SelectStep.restoreStep('target');};
                    source.append(b);
                }
                MobileAbilityChoices.present(source,()=>optional);
            };
            window.choiceTest.render(['공격','저지']);
        }""")
        popup=self.page.locator("#mobile-ability-choice-dialog")
        expect(self.page.locator("#option-buttons")).to_be_visible()
        expect(popup).to_be_hidden()
        self.page.evaluate("""() => window.choiceTest.render([
            '타고난 반사신경을 손에 더하기 '.repeat(4), '사용 불가', '덱에 남기기'])""")
        expect(popup).to_be_visible()
        expect(popup.locator(".mac-option")).to_have_count(3)
        expect(popup.locator(".mac-option").nth(1)).to_be_disabled()
        expect(popup.locator(".mac-cancel")).to_be_hidden()
        # Settings is a nested modal, not an engine selection or a cancel.
        popup.locator(".mobile-modal-settings").tap()
        settings=self.page.locator("#mobile-settings-dialog")
        expect(settings).to_be_visible()
        expect(popup).to_have_attribute("open","")
        self.assertEqual(self.page.evaluate("window.choiceTest.clicks"),0)
        self.page.evaluate("window.MarvelTouch.back()")
        expect(settings).to_be_hidden()
        expect(popup).to_be_visible()
        self.assertEqual(self.page.evaluate("document.body.dataset.selectionStep"),"effect")
        self.page.keyboard.press("Escape")
        expect(popup).to_have_attribute("open", "")
        expect(popup).to_be_visible()
        result=self.page.evaluate("""() => {
            const d=document.getElementById('mobile-ability-choice-dialog');
            const before=d.open;
            const handled=window.MarvelTouch.back();
            return {before,handled,after:d.open,step:document.body.dataset.selectionStep,
                count:document.querySelectorAll('#option-buttons > button').length,
                clicks:window.choiceTest.clicks};
        }""")
        self.assertEqual(result, {"before":True,"handled":True,"after":True,"step":"effect","count":3,"clicks":0})
        expect(popup).to_be_visible()
        for width,height in [(915,412),(740,360)]:
            self.page.set_viewport_size({"width":width,"height":height})
            self.bounds(popup)
            box=popup.bounding_box()
            self.assertLessEqual(abs(box["x"]+box["width"]/2-width/2),2)
            self.assertLessEqual(box["height"],height*.8+2)
        popup.locator(".mac-option").first.tap()
        expect(popup).to_be_hidden()
        self.assertEqual(self.page.evaluate("window.choiceTest.clicks"),1)
        expect(self.page.locator("#option-buttons")).to_be_hidden()
        # Canceling target selection can restore the same long option list.
        self.page.evaluate("""async () => {
            const {SelectStep}=await import('/public/js/marvel/select.js');
            document.querySelector('#option-buttons .clicked').classList.remove('clicked');
            SelectStep.restoreStep('effect');
        }""")
        expect(popup).to_be_visible()
        self.page.evaluate("document.getElementById('option-buttons').replaceChildren()")
        expect(popup).to_be_hidden()
        # Many short choices also exceed the rail's measured capacity.
        self.page.evaluate("() => window.choiceTest.render(Array.from({length:14},(_,i)=>'능력 '+i))")
        expect(popup).to_be_visible()
        self.assertTrue(popup.locator(".mac-list").evaluate("el => el.scrollHeight > el.clientHeight"))
        # No manual fallback button; all original actions remain reachable
        # through the scrollable popup, including the last offscreen option.
        expect(popup.locator(".mac-fallback")).to_have_count(0)
        expect(popup.locator(".mac-option")).to_have_count(14)
        self.assertEqual(self.page.evaluate("window.choiceTest.clicks"),1)
        popup.locator(".mac-option").last.scroll_into_view_if_needed()
        popup.locator(".mac-option").last.tap()
        expect(popup).to_be_hidden()
        self.assertEqual(self.page.evaluate("window.choiceTest.clicks"),2)
        self.page.evaluate("document.getElementById('option-buttons').replaceChildren()")
        expect(popup).to_be_hidden()
        self.assertEqual(self.errors, [])

    def test_mobile_status_card_aspect_ratio(self):
        self.start_game()
        result = self.page.evaluate("""() => {
            const parent=document.getElementById('area-villain');
            const card=document.createElement('div');
            card.className='card type-status-card gain-status';
            card.innerHTML='<div class="face"><div class="image"></div></div>';
            parent.append(card);
            try {
                const face=card.querySelector('.face');
                const art=getComputedStyle(face.querySelector('.image'),'::before');
                const root=getComputedStyle(document.documentElement);
                return {w:card.offsetWidth,h:card.offsetHeight,
                    fw:face.offsetWidth,fh:face.offsetHeight,
                    iw:parseFloat(art.width),ih:parseFloat(art.height),
                    width:parseFloat(root.getPropertyValue('--card-width')),
                    height:parseFloat(root.getPropertyValue('--card-height')),
                    animation:getComputedStyle(face).animationName};
            } finally {card.remove();}
        }""")
        self.assertAlmostEqual(result["w"], result["width"] * .5, delta=1)
        self.assertAlmostEqual(result["h"], result["height"] * .5, delta=1)
        self.assertAlmostEqual(result["fw"], result["w"], delta=1)
        self.assertAlmostEqual(result["fh"], result["h"], delta=1)
        self.assertAlmostEqual(result["iw"], result["w"], delta=1)
        self.assertAlmostEqual(result["ih"], result["h"], delta=1)
        self.assertEqual(result["animation"], "none")

    def test_mobile_status_badge_and_touch_cleanup(self):
        self.start_game()
        result=self.page.evaluate("""async () => {
            const {renderMobileStatusBadge}=await import('/public/js/marvel/ko-status.js');
            const board=document.getElementById('area-villain');
            const nodes=[];
            const result=[];
            for(const name of ['Tough','Stunned','Confused']) {
                const el=document.createElement('div');
                el.className='card type-status-card';
                el.innerHTML='<div class="face"><div class="image"></div></div>';
                board.append(el);nodes.push(el);
                renderMobileStatusBadge(el,'StatusCard',name,true);
                const badge=el.querySelector('.mobile-status-badge');
                result.push({label:badge.textContent,display:getComputedStyle(badge).display,
                    hit:getComputedStyle(badge).pointerEvents,art:getComputedStyle(el.querySelector('.image'),'::before').backgroundImage});
                renderMobileStatusBadge(el,'StatusCard',name,false);
                if(el.querySelector('.mobile-status-badge'))throw new Error('stale badge');
            }
            nodes.forEach(n=>n.remove());
            const ghost=document.getElementById('touch-drag-ghost'), zone=document.getElementById('touch-drop-zone');
            ghost.hidden=false;zone.hidden=false;
            document.dispatchEvent(new Event('mobile-prompt-reset'));
            return {result,clean:ghost.hidden&&zone.hidden,
                inert:getComputedStyle(zone).pointerEvents==='none'};
        }""")
        self.assertEqual([r["label"] for r in result["result"]],["◆ 강인함","✦ 기절","? 혼란"])
        for badge in result["result"]:
            self.assertEqual(badge["display"],"flex")
            self.assertEqual(badge["hit"],"none")
            self.assertEqual(badge["art"],"none")
        self.assertTrue(result["clean"])
        self.assertTrue(result["inert"])
        self.assertEqual(self.errors, [])

    def test_ko_generated_drone(self):
        self.goto("/main")
        result = self.page.evaluate("""async () => {
            const {koGeneratedCard}=await import('/public/js/marvel/ko-status.js');
            const {koTraitLabel}=await import('/public/js/marvel/ko-traits.js');
            return {drone:koGeneratedCard('Minion','ultron_facedown_drone','Drone Minion',true),
                notInPlay:koGeneratedCard('Minion','ultron_facedown_drone','Drone Minion',false)===undefined,
                other:koGeneratedCard('Minion','01143','Advanced Ultron Drone',true)===undefined,
                trait:koTraitLabel('DRONE')};
        }""")
        self.assertEqual(result["drone"]["name"], "드론 하수인")
        self.assertIn("버린 카드 더미", result["drone"]["text"])
        self.assertTrue(result["notInPlay"])
        self.assertTrue(result["other"])
        self.assertEqual(result["trait"], "드론")

    def test_ko_obligation_form_choice(self):
        self.goto("/main")
        result = self.page.evaluate("""async () => {
            const {koHtml}=await import('/public/js/marvel/ko-game.js');
            return ['Flip to alter-ego form','Flip to hero form',
                '<span data-id="1">Flip to alter-ego form</span>'].map(koHtml);
        }""")
        self.assertEqual(result, ["일상 형태로 변신", "히어로 형태로 변신",
            '<span data-id="1">일상 형태로 변신</span>'])

    def test_ko_status_and_statistics(self):
        self.goto("/main")
        result = self.page.evaluate("""async () => {
            const {koStatusCard} = await import('/public/js/marvel/ko-status.js');
            const {koLabel, koStatistic, koHtml} = await import('/public/js/marvel/ko-game.js');
            return {cards:['Tough','Stunned','Confused'].map(n=>koStatusCard('StatusCard',n)),
                other:koStatusCard('Event','Tough') === undefined,
                title:koLabel('STATISTIC'),
                spell:koLabel('Spell Mastery'),
                starting:['Add Innate Reflexes to your hand (Starting)',
                    'Put Innate Reflexes into your hand (Starting)',
                    'Leave Innate Reflexes in your deck'].map(koHtml),
                startingMarkup:koHtml('<span data-id="60038">Add Innate Reflexes to your hand (Starting)</span>'),
                untouched:koHtml('Innate Reflexes'),
                events:['Resolve','Resolved','Enters Play','Resource','Defeated'].map(koStatistic),
                html:koHtml('<span data-id="Resolved">Resolved x2</span>')};
        }""")
        self.assertEqual([c["name"] for c in result["cards"]], ["강인함", "기절", "혼란"])
        self.assertTrue(all("버립니다" in c["text"] for c in result["cards"]))
        self.assertTrue(result["other"])
        self.assertEqual(result["title"], "통계")
        self.assertEqual(result["spell"], "주문 숙달")
        self.assertEqual(result["starting"], ["타고난 반사신경을 손에 더하기 (시작 시)", "타고난 반사신경을 손에 더하기 (시작 시)", "타고난 반사신경을 덱에 남기기"])
        self.assertEqual(result["startingMarkup"], '<span data-id="60038">타고난 반사신경을 손에 더하기 (시작 시)</span>')
        self.assertEqual(result["untouched"], "Innate Reflexes")
        self.assertEqual(result["events"], ["효과 처리", "효과 처리 완료", "플레이 영역에 들어옴", "자원으로 사용", "격파"])
        self.assertEqual(result["html"], '<span data-id="Resolved">효과 처리 완료 2회</span>')

    def test_rule_dictionary(self):
        self.start_game()
        self.page.locator("#right-side-bar-handle").tap()
        self.page.locator("#mobile-settings-rule-help").tap()
        dictionary=self.page.locator("#mobile-rule-dictionary")
        expect(dictionary).to_be_visible()
        search=dictionary.get_by_role("searchbox")
        search.fill("Surge")
        expect(dictionary.locator("summary")).to_have_text("쇄도 (Surge)")
        dictionary.locator("summary").tap()
        expect(dictionary.locator("details p")).to_contain_text("추가 조우 카드 1장")
        search.fill("수렁")
        expect(dictionary.locator("summary")).to_have_text("수렁 (Hazard)")
        dictionary.get_by_role("button",name="닫기 ×").tap()
        expect(dictionary).to_be_hidden()
        expect(self.page.locator("#mobile-settings-dialog")).to_be_visible()
        self.page.locator("#mobile-settings-dialog").get_by_role("button",name="닫기 ×").tap()
        result=self.page.evaluate("""async () => {
            const {ruleHelp,relatedRules,renderRelatedRules}=await import('/public/js/marvel/ko-rule-help.js');
            const {progressSummary}=await import('/public/js/marvel/mobile-prompt.js');
            const el=document.createElement('div');
            renderRelatedRules(el,relatedRules('Surge.','쇄도.'));
            el.querySelector('button').click();
            return {count:ruleHelp.filter(r=>r.category==='키워드').length,description:el.querySelector('.rule-help-detail').textContent,
                noToughness:!relatedRules('Tough','강인함').some(x=>x.id==='Toughness'),
                hazard:relatedRules('','',{hazard:1}).some(x=>x.id==='Hazard'),
                surge:progressSummary('Reveal Encounter Cards','Card would surge against Peter Parker').action};
        }""")
        self.assertEqual(result["count"],26)
        self.assertIn("추가 조우 카드 1장",result["description"])
        self.assertTrue(result["noToughness"])
        self.assertTrue(result["hazard"])
        self.assertEqual(result["surge"],"쇄도 · 추가 조우 카드 공개")
        self.assertEqual(self.errors,[])

    def test_bundled_combat_sounds(self):
        self.goto("/main")
        for name in ["hit_heavy","shield_block","threat_up","threat_down","status_on","status_off","villain_phase","villain_advance","victory","defeat","ready_card","exhaust_card"]:
            response = self.context.request.get(BASE + f"/{name}.wav")
            self.assertTrue(response.ok, name)
            data = response.body()
            self.assertEqual(data[:4], b"RIFF", name)
            self.assertEqual(data[8:12], b"WAVE", name)
            self.assertGreater(len(data), 1000, name)

    def test_mobile_forecast_encounter_total(self):
        self.goto("/main")
        result=self.page.evaluate("""async () => {
            const {forecastText}=await import('/public/js/marvel/mobile-forecast.js');
            const player={is_eliminated:false,area_hero:[],engaged_enemies:[]};
            const scheme=(hazard,visible=true)=>({card_type:'EncounterSideScheme',
                is_face_up:true,isVisible:()=>visible,info:{hazard}});
            const world={players:[player],area_villain:[],area_schemes_main:[],area_schemes_side:[]};
            const forecast=()=>forecastText(world);
            const base=forecast();
            world.area_schemes_side=[scheme(1)];
            const one=forecast();
            world.players=[player,player,{...player,is_eliminated:true}];
            world.area_schemes_side=[scheme(1),scheme(2),scheme(5,false)];
            const multiple=forecast();
            return {base,one,multiple};
        }""")
        self.assertTrue(result["base"]["summary"].endswith("조우 1"))
        self.assertTrue(result["one"]["summary"].endswith("조우 2"))
        self.assertIn("조우 카드 기본 1장 · 공개된 위험 아이콘 1개 · 총 2장",result["one"]["details"])
        self.assertTrue(result["multiple"]["summary"].endswith("조우 5"))
        self.assertIn("조우 카드 기본 2장 · 공개된 위험 아이콘 3개 · 총 5장",result["multiple"]["details"])
        self.assertEqual(self.errors,[])

    def test_mobile_prompt_summary(self):
        self.goto("/main")
        result=self.page.evaluate("""async () => {
            const {phaseLabel,askSummary,targetSummary,paymentSummary,progressSummary}=await import('/public/js/marvel/mobile-prompt.js');
            const {EffectDescriptor}=await import('/public/js/marvel/data.js');
            const e=new EffectDescriptor({name:'Resolve Mulligans',target_num_range:[0,6],all_legal_targets:[1,2,3,4,5,6]});
            e.selected_targets=[1,2];
            const custom=new EffectDescriptor({name:'Choose a card with a printed energy resource',target_num_range:[1,1]});
            const cost=new EffectDescriptor({name:'Play',target_num_range:[0,0]});
            return {phase:phaseLabel('Player 1 Turn',2),target:targetSummary(e),custom:targetSummary(custom),
                cost:paymentSummary(cost,2,['3'],false,false),typedCost:paymentSummary(cost,1,['RY'],false,false,'R'),
                unknown:progressSummary('Enemy Activation','Custom scenario: do not discard this card')===undefined,
                customAsk:askSummary({event_name:'WhenPlayerChooseAbility',ability_type:'Normal',show_cancel:false,options:[custom]},'Player 1 Turn','Choose a card with a printed energy resource')===undefined};
        }""")
        self.assertEqual(result["phase"],"R2 · 플레이어")
        self.assertEqual(result["target"]["action"],"교체할 카드 선택")
        self.assertIn("0~6",result["target"]["count"])
        self.assertEqual(result["cost"]["count"],"2/3")
        self.assertEqual(result["typedCost"]["payment"],{"paid":"R","required":["RY"]})
        self.assertEqual(result["custom"]["context"],"Choose a card with a printed energy resource")
        self.assertTrue(result["unknown"])
        self.assertTrue(result["customAsk"])

    def test_ko_core_choice_audit(self):
        self.goto("/main")
        cases = [["Exhaust Carol Danvers → remove Family Emergency from the game","Carol Danvers 소진 → 이 의무 카드를 게임에서 제거"],["You are stunned. This card gains surge. Discard this obligation","기절합니다. 이 카드는 쇄도를 얻습니다. 이 의무 카드를 버립니다."],["Exhaust Jennifer Walters → remove Legal Work from the game","Jennifer Walters 소진 → 이 의무 카드를 게임에서 제거"],["Give the main scheme 1 acceleration token. Discard this obligation","주요 음모에 가속 토큰 1개를 놓습니다. 이 의무 카드를 버립니다."],["Exhaust Tony Stark → remove Business Problems from the game","Tony Stark 소진 → 이 의무 카드를 게임에서 제거"],["Exhaust each upgrade you control. Discard this obligation","당신이 조종하는 각 업그레이드를 소진합니다. 이 의무 카드를 버립니다."],["Exhaust T'Challa → remove Affairs of State from the game","T'Challa 소진 → 이 의무 카드를 게임에서 제거"],["Choose and discard a BLACK PANTHER upgrade you control. Discard this obligation","당신이 조종하는 BLACK PANTHER 업그레이드 1장을 선택해 버립니다. 이 의무 카드를 버립니다."],["Place 2 threat here","이 음모에 위협 2 놓기"],["Put the top card of your deck into play facedown, engaged with you as a Drone minion","당신의 덱 맨 위 카드 1장을 뒷면 상태인 드론 하수인으로 당신과 교전 중이도록 플레이 영역에 내려놓기"],["Put the top card of their deck into play facedown, engaged with them as a DRONE minion","해당 플레이어의 덱 맨 위 카드 1장을 뒷면 상태인 드론 하수인으로 그 플레이어와 교전 중이도록 플레이 영역에 내려놓기"],["Put the top card of the deck into play facedown, engaged with you as a DRONE minion","덱 맨 위 카드 1장을 뒷면 상태인 드론 하수인으로 당신과 교전 중이도록 플레이 영역에 내려놓기"],["Select 2 cards to swap","서로 교체할 카드 2장 선택"],["Assign 3 damage","피해 3점 배분"],["Discard 2 cards at random from your hand","손에서 무작위 카드 2장 버리기"],["Ultron advanced","Ultron 다음 단계로 진행함"],["Rhino placed 1 'Acceleration' token","Rhino 'Acceleration' 토큰 1개 놓음"]]
        result = self.page.evaluate("""async cases => {
            const {koHtml}=await import('/public/js/marvel/ko-game.js');
            return cases.map(c=>koHtml(c[0]));
        }""", cases)
        self.assertEqual(result, [c[1] for c in cases])

    def test_ko_dynamic_choices(self):
        self.goto("/main")
        result = self.page.evaluate("""async () => {
            const {koHtml} = await import('/public/js/marvel/ko-game.js');
            return ['Take 2 damage', 'Place 1 threat on the main scheme',
                    '<u>하이드라 폭탄마</u> was revealed', 'Draw 3 cards'].map(koHtml);
        }""")
        self.assertEqual(result, ['피해 2점 입기', '주요 음모에 위협 1 놓기',
                                  '<u>하이드라 폭탄마</u> 공개됨', '카드 3장 뽑기'])

    def test_ko_engine_messages(self):
        self.goto("/main")
        result = self.page.evaluate("""async () => {
            const {koHtml} = await import('/public/js/marvel/ko-game.js');
            return [
                '<a class="log-card" data-id="19">Rhino</a> will attack <u>Spider-Man</u> (+0)',
                '<u>Spider-Man</u> will take 3 damage from <u>Rhino</u>',
                '<u>Rhino</u> was defeated',
                'Encounter Deck was shuffled',
                '<u>Spider-Man</u> readied',
                '<u>하이드라 폭탄마</u> is being revealed',
                'Exhaust Peter Parker → remove Eviction Notice from the game',
                'Unknown future text'
            ].map(koHtml);
        }""")
        self.assertEqual(result, [
            '<a class="log-card" data-id="19">Rhino</a> 공격 예정: <u>Spider-Man</u> (+0)',
            '<u>Spider-Man</u> 피해 3점 입을 예정 · 원인: <u>Rhino</u>',
            '<u>Rhino</u> 격파됨',
            'Encounter Deck 섞음',
            '<u>Spider-Man</u> 준비됨',
            '<u>하이드라 폭탄마</u> 공개 중',
            'Peter Parker 소진 → 퇴거 통지를 게임에서 제거',
            'Unknown future text',
        ])

    def test_ko_verified_glossary(self):
        self.goto("/main")
        result = self.page.evaluate("""async () => {
            const {koCard,koCardSource} = await import('/public/js/marvel/ko-cards.js');
            const {normalizeKoCardText} = await import('/public/js/marvel/ko-glossary.js');
            const ids = ['01005','02021','27002'];
            const text = '히어로 반응 (공격): 기본 능력을 사용한 직후 적에게 피해 6을 줍니다. (기본 능력 사용당 최대 1회.)';
            const normalized = normalizeKoCardText(text);
            return {cards:ids.map(koCard), sources:ids.map(koCardSource),
                duplicate:koCardSource('02034'), normalized,
                idempotent:normalized === normalizeKoCardText(normalized),
                unchanged:normalizeKoCardText('반응 능력 1개를 해결합니다. 카드 3장. 피해량만큼 위협을 놓습니다.'),
                other:koCard('01087').text};
        }""")
        self.assertEqual(result["sources"], ["verified"] * 3)
        self.assertEqual(result["duplicate"], "draft")
        self.assertEqual(result["cards"][0]["text"], "히어로 행동(공격): 적 하나에게 피해 8점을 입힙니다.")
        self.assertEqual(result["cards"][1]["text"], "빌런에게 장착합니다.\\n★ 강제 반응: 빌런이 당신을 공격한 후, 호박 폭탄을 버리고 당신은 간접 피해 2점을 입습니다.\\n히어로 행동: 물리력 자원 2개를 소모 → 이 카드를 버림.".replace("\\n", "\n"))
        self.assertEqual(result["cards"][2]["text"], "히어로 반응(공격): Ghost-Spider가 기본 기능을 사용한 후, 적 하나에게 피해 6점을 입힙니다. (기본 기능 사용마다 최대 1회.)")
        self.assertEqual(result["normalized"], "히어로 반응(공격): 기본 기능을 사용한 후, 적에게 피해 6점을 입힙니다. (기본 기능 사용마다 최대 1회.)")
        self.assertTrue(result["idempotent"])
        self.assertEqual(result["unchanged"], "반응 능력 1개를 해결합니다. 카드 3장. 피해량만큼 위협을 놓습니다.")
        self.assertIn("피해 3점을 입힙니다", result["other"])

    def test_ko_additional_physical_cards(self):
        self.goto("/main")
        result = self.page.evaluate("""async () => {
            const {koCard,koCardSource} = await import('/public/js/marvel/ko-cards.js');
            const {normalizeKoCardText,koGlossary} = await import('/public/js/marvel/ko-glossary.js');
            const ids = ['01004','01008','01009','01186','01190'];
            return {texts:ids.map(id=>koCard(id).text), sources:ids.map(koCardSource),
                scheme:koGlossary['scheme (verb)'],
                normalized:normalizeKoCardText('예비로 둔 카드. 사용 (카운터 3).')};
        }""")
        self.assertEqual(result["sources"], ["verified"] * 5)
        self.assertIn('그 카드의 "공개될 때" 효과를 모두 무효화합니다', result["texts"][0])
        self.assertIn("카운터가 모두 사라지면 이 카드를 버립니다", result["texts"][1])
        self.assertIn("대신 거미줄 포획을 버립니다", result["texts"][2])
        self.assertEqual(result["texts"][3], "공개될 때: 빌런이 암약합니다.")
        self.assertIn("따로 놓아둔 당신의 숙적 하수인", result["texts"][4])
        self.assertIn("이 카드는 쇄도를 얻습니다", result["texts"][4])
        self.assertEqual(result["scheme"], "암약")
        self.assertEqual(result["normalized"], "따로 놓아둔 카드. 사용(카운터 3).")

    def test_ko_spider_man_physical_cards(self):
        self.goto("/main")
        result = self.page.evaluate("""async () => {
            const {koCard,koCardSource} = await import('/public/js/marvel/ko-cards.js');
            const {koLabel} = await import('/public/js/marvel/ko-game.js');
            const {koGlossary} = await import('/public/js/marvel/ko-glossary.js');
            return {hero:koCard('01001a').text, defense:koCard('01003').text,
                sources:['01001a','01003'].map(koCardSource),
                label:koLabel('Spider-Sense'),
                status:['tough (status)','stunned (status)','confused (status)'].map(k=>koGlossary[k])};
        }""")
        self.assertEqual(result["hero"], "스파이더센스 — 난입: 빌런이 당신에게 공격을 개시할 때, 카드 1장을 뽑습니다.")
        self.assertEqual(result["defense"], "난입(방어): 당신이 공격으로 피해를 입으려 할 때, 그 피해를 모두 방지합니다.")
        self.assertEqual(result["sources"], ["verified"] * 2)
        self.assertEqual(result["label"], "스파이더센스")
        self.assertEqual(result["status"], ["강인함", "기절", "혼란"])

    def test_ko_justice_and_peter_parker(self):
        self.goto("/main")
        result = self.page.evaluate("""async () => {
            const {koCard,koCardSource} = await import('/public/js/marvel/ko-cards.js');
            const {normalizeKoCardText,koGlossary} = await import('/public/js/marvel/ko-glossary.js');
            return {justice:koCard('01060').text, peter:koCard('01001b').text,
                sources:['01060','01001b'].map(koCardSource),
                normalized:normalizeKoCardText('위협 3을 제거합니다. (라운드당 1회 제한.)'),
                unchanged:normalizeKoCardText('위협 3을 놓습니다. 위협을 2만큼 제거합니다.'),
                recover:koGlossary['recover']};
        }""")
        self.assertEqual(result["justice"], "히어로 행동(저지): 음모 하나에서 위협을 3만큼 제거합니다(이 카드에 정신력 자원을 지불했다면 대신 4만큼 제거합니다).")
        self.assertEqual(result["peter"], "과학자 — 자원: 정신력 자원을 생성합니다(라운드마다 1회 제한).")
        self.assertEqual(result["sources"], ["verified"] * 2)
        self.assertEqual(result["normalized"], "위협을 3만큼 제거합니다. (라운드마다 1회 제한.)")
        self.assertEqual(result["unchanged"], "위협 3을 놓습니다. 위협을 2만큼 제거합니다.")
        self.assertEqual(result["recover"], "회복")

    def test_ko_rulebook_terminology(self):
        self.goto("/main")
        result = self.page.evaluate("""async () => {
            const {koGlossary,normalizeKoCardText} = await import('/public/js/marvel/ko-glossary.js');
            const {koLabel} = await import('/public/js/marvel/ko-game.js');
            const {koStatusCard} = await import('/public/js/marvel/ko-status.js');
            const {plainKo} = await import('/public/js/marvel/ko-local.js');
            return {
                resources:['mental','physical','energy','wild'].map(k=>koGlossary[k]),
                aspects:['Aggression','Justice','Leadership','Protection'].map(koLabel),
                statuses:['Tough','Stunned','Confused'].map(k=>koStatusCard('StatusCard',k).text),
                sets:['Standard Set','Expert Set','Modular Set'].map(koLabel),
                symbols:plainKo('[mental] [physical] [energy] [wild] [per_hero]'),
                normalized:normalizeKoCardText('당신이 지배하는 카드. 버린 더미.')
            };
        }""")
        self.assertEqual(result["resources"], ["정신력","물리력","에너지","만능"])
        self.assertEqual(result["aspects"], ["용맹","정의","통솔","수호"])
        self.assertEqual(result["statuses"], ["이 캐릭터가 피해를 입으려 하면, 대신 이 카드를 버립니다.",
            "이 캐릭터가 공격하려 하면, 대신 이 카드를 버립니다.",
            "이 캐릭터가 저지하려 하거나 암약하려 하면, 대신 이 카드를 버립니다."])
        self.assertEqual(result["sets"], ["일반 조우 세트","전문가 조우 세트","모듈식 조우 세트"])
        self.assertEqual(result["symbols"], "정신력 물리력 에너지 만능 플레이어마다")
        self.assertEqual(result["normalized"], "당신이 조종하는 카드. 버린 카드 더미.")

    def test_ko_rules_reference_keywords(self):
        self.goto("/main")
        result = self.page.evaluate("""async () => {
            const {koKeywords,koKeywordLabel,koGlossary} = await import('/public/js/marvel/ko-glossary.js');
            const {koLabel} = await import('/public/js/marvel/ko-game.js');
            return {count:Object.keys(koKeywords).length,
                labels:['Toughness','Tough','Steady','Stalwart','Hinder 2','Retaliate 1','Incite X','Victory 3','Teamwork(Goblin)','Requirement(mental)','Uses(web 3)'].map(koLabel),
                timing:[koGlossary.then,koGlossary.instead,koGlossary['triggering condition']],
                untouched:koKeywordLabel('Retaliate 1 after attacking') === undefined,
                shared:Object.entries(koKeywords).every(([key,value])=>koLabel(key)===value)};
        }""")
        self.assertEqual(result["count"], 26)
        self.assertEqual(result["labels"], ["강인","강인함","의연","견고","교란 2","반격 1","진척 X","승점 3","팀워크(Goblin)","필수(mental)","사용(web 3)"])
        self.assertEqual(result["timing"], ["그러고 나서","대신","격발 조건"])
        self.assertTrue(result["untouched"])
        self.assertTrue(result["shared"])

    def test_ko_core_encounters_and_reprints(self):
        self.goto("/main")
        result = self.page.evaluate("""async () => {
            const {koCard,koCardSource} = await import('/public/js/marvel/ko-cards.js');
            const {koAliases} = await import('/public/js/marvel/ko-aliases.js');
            const {coreEncounterDraft} = await import('/public/js/marvel/ko-core-encounter.js');
            return {aliases:Object.keys(koAliases).length, drafts:Object.keys(coreEncounterDraft).length,
                klaw:koCard('01116a').name, ultron:koCard('01138a').name,
                reprint:koCard('08014').name, original:koCard('01062').name,
                source:koCardSource('08014'), unknown:koCard('99999')===undefined};
        }""")
        self.assertEqual(result["aliases"], 80)
        self.assertEqual(result["drafts"], 61)
        self.assertEqual(result["klaw"], "지하 경제")
        self.assertEqual(result["ultron"], "NORAD 습격")
        self.assertEqual(result["reprint"], result["original"])
        self.assertEqual(result["source"], "reprint")
        self.assertTrue(result["unknown"])

    def test_ko_imported_pack_priority(self):
        self.goto("/main")
        result=self.page.evaluate("""async () => {
            const {KO_IMPORTED_KEY,cleanImportedCards}=await import('/public/js/marvel/ko-local.js');
            const {koCard,koCardSource,refreshKoCards}=await import('/public/js/marvel/ko-cards.js');
            const clean=cleanImportedCards({'09002':{name:'Wong',text:'타고난 재능'},'01001a':{name:'오류',text:'틀린 번역'},'07034':{name:'오류',text:'틀린 번역'},'bad':{name:'오류',text:'오류'}});
            localStorage.setItem(KO_IMPORTED_KEY,JSON.stringify(clean));refreshKoCards();
            const result={ids:Object.keys(clean),doctor:koCard('09002').text,source:koCardSource('09002'),hero:koCard('01001a').name,wreck:koCard('07034').name};
            localStorage.removeItem(KO_IMPORTED_KEY);refreshKoCards();return result;
        }""")
        self.assertEqual(result["doctor"],"타고난 재능")
        self.assertEqual(result["source"],"imported")
        self.assertEqual(result["hero"],"Spider-Man")
        self.assertEqual(result["wreck"],"강화하다!")
        self.assertNotIn("bad",result["ids"])
        self.goto("/artwork")
        expect(self.page.locator("#ko-pack-install")).to_be_visible()

    def test_ko_imported_character_names_batch_one(self):
        self.goto("/main")
        result = self.page.evaluate("""async () => {
            const {KO_IMPORTED_KEY}=await import('/public/js/marvel/ko-local.js');
            const {koCard,koCardSource,refreshKoCards}=await import('/public/js/marvel/ko-cards.js');
            const {normalizeImportedKoText}=await import('/public/js/marvel/ko-glossary.js');
            const sample='닥터 스트레인지 카드. 스파이더맨, 피터 파커, 스티븐 스트레인지, 고스트 스파이더, 그웬 스테이시, 블랙 캣, 닉 퓨리. 버린 더미. 스파이더센스. 거미줄 날아차기.';
            const before=koCard('01001a').text;
            const saved=localStorage.getItem(KO_IMPORTED_KEY);
            try {
                localStorage.setItem(KO_IMPORTED_KEY, JSON.stringify({'09002':{name:'Wong',text:sample},'01001a':{name:'오류',text:'틀린 번역'}}));
                refreshKoCards();
                const normalized=normalizeImportedKoText(sample);
                return {text:koCard('09002').text, source:koCardSource('09002'),
                    verified:koCard('01001a').text===before && koCardSource('01001a')==='verified',
                    idempotent:normalizeImportedKoText(normalized)===normalized};
            } finally {
                if(saved===null)localStorage.removeItem(KO_IMPORTED_KEY);
                else localStorage.setItem(KO_IMPORTED_KEY,saved);
                refreshKoCards();
            }
        }""")
        self.assertEqual(result["text"], "Doctor Strange 카드. Spider-Man, Peter Parker, Stephen Strange, Ghost-Spider, Gwen Stacy, Black Cat, Nick Fury. 버린 카드 더미. 스파이더센스. 거미줄 날아차기.")
        self.assertEqual(result["source"], "imported")
        self.assertTrue(result["verified"])
        self.assertTrue(result["idempotent"])

    def test_ko_imported_character_names_batch_two(self):
        self.goto("/main")
        result = self.page.evaluate("""async () => {
            const {normalizeImportedKoText}=await import('/public/js/marvel/ko-glossary.js');
            const {KO_IMPORTED_KEY}=await import('/public/js/marvel/ko-local.js');
            const {koCard,koCardSource,refreshKoCards}=await import('/public/js/marvel/ko-cards.js');
            const sample="캡틴 아메리카 · 스티브 로저스 · 캡틴 마블 · 캐럴 댄버스 · 아이언맨 · 토니 스타크 · 블랙 팬서 · 트찰라 · 쉬헐크 · 제니퍼 월터스 · 미즈 마블 · 카말라 칸 · 브루스 배너 · 오딘슨 · 블랙 위도우 · 나타샤 로마노프 · 호크아이 · 클린트 바튼 · 스파이더 우먼 · 제시카 드루 · 앤트맨 · 스콧 랭 · 와스프 · 나디아 반 다인 · 퀵실버 · 피에트로 막시모프 · 스칼렛 위치 · 완다 막시모프 · 스타로드 · 피터 퀼 · 로켓 라쿤 · 가모라 · 드랙스 · 그루트 · 모니카 램보 · 워 머신 · 제임스 로즈 · 마일스 모랄레스 · 샘 알렉산더 · 아이언하트 · 리리 윌리엄스 · 사이클롭스 · 스콧 서머스 · 진 그레이 · 울버린 · 갬빗 · 레미 르보 · 키티 프라이드 · 섀도우 캣 · 오로로 먼로 · 피오트르 라스푸틴 · 콜로서스 · 데드풀 · 웨이드 윌슨";
            const unchanged='비전, 폭풍, 로그, 헐크, 레드 헐크, 피닉스, 스파이더센스, 기본 기능';
            const normalized=normalizeImportedKoText(sample);
            const saved=localStorage.getItem(KO_IMPORTED_KEY);
            const before=koCard('01001a').text;
            try {
                localStorage.setItem(KO_IMPORTED_KEY,JSON.stringify({'09002':{name:'Wong',text:sample},'01001a':{name:'오류',text:sample}}));
                refreshKoCards();
                return {text:koCard('09002').text, source:koCardSource('09002'),
                    protected:koCard('01001a').text===before && koCardSource('01001a')==='verified',
                    idempotent:normalizeImportedKoText(normalized)===normalized,
                    unchanged:normalizeImportedKoText(unchanged)};
            } finally {
                if(saved===null)localStorage.removeItem(KO_IMPORTED_KEY);
                else localStorage.setItem(KO_IMPORTED_KEY,saved);
                refreshKoCards();
            }
        }""")
        self.assertEqual(result["text"], "Captain America · Steve Rogers · Captain Marvel · Carol Danvers · Iron Man · Tony Stark · Black Panther · T'Challa · She-Hulk · Jennifer Walters · Ms. Marvel · Kamala Khan · Bruce Banner · Odinson · Black Widow · Natasha Romanoff · Hawkeye · Clint Barton · Spider-Woman · Jessica Drew · Ant-Man · Scott Lang · Wasp · Nadia Van Dyne · Quicksilver · Pietro Maximoff · Scarlet Witch · Wanda Maximoff · Star-Lord · Peter Quill · Rocket Raccoon · Gamora · Drax · Groot · Monica Rambeau · War Machine · James Rhodes · Miles Morales · Sam Alexander · Ironheart · Riri Williams · Cyclops · Scott Summers · Jean Grey · Wolverine · Gambit · Remy LeBeau · Kitty Pryde · Shadowcat · Ororo Munroe · Piotr Rasputin · Colossus · Deadpool · Wade Wilson")
        self.assertEqual(result["source"], "imported")
        self.assertTrue(result["protected"])
        self.assertTrue(result["idempotent"])
        self.assertEqual(result["unchanged"], "비전, 폭풍, 로그, 헐크, 레드 헐크, 피닉스, 스파이더센스, 기본 기능")

    def test_ko_imported_character_names_batch_three(self):
        self.goto("/main")
        result = self.page.evaluate("""async () => {
            const {normalizeImportedKoText}=await import('/public/js/marvel/ko-glossary.js');
            const {KO_IMPORTED_KEY}=await import('/public/js/marvel/ko-local.js');
            const {koCard,koCardSource,refreshKoCards}=await import('/public/js/marvel/ko-cards.js');
            const sample="라이노 · 울트론 · 그린 고블린 · 노먼 오스본 · 썬더볼 · 파일 드라이버 · 레드 스컬 · 크로스본즈 · 태스크마스터 · 매그니토 · 타노스 · 마담 하이드라 · 닥터 옥토퍼스 · 미스테리오 · 벌처 · 쇼커 · 샌드맨 · 스콜피온 · 일렉트로 · 툼스톤 · 타이거 샤크 · 라디오액티브 맨 · 멜터 · 바론 제모 · 바론 모르도 · 도르마무 · 프록시마 미드나이트 · 컬 옵시디언 · 코르버스 글레이브 · 에보니 모 · 로난의 · 클로우 · 불도저의 · 렉커 · 휠윈드 · 모도크";
            const unchanged="독, 전갈, 모래 인간, 클로, 캉, 칸, 로난드, 불도저로 길을 밀다, 고블린 글라이더, 하이드라 군인, 일렉트로닉";
            const normalized=normalizeImportedKoText(sample);
            const saved=localStorage.getItem(KO_IMPORTED_KEY);
            const before=koCard('07004').text;
            try {
                localStorage.setItem(KO_IMPORTED_KEY,JSON.stringify({'09002':{name:'Wong',text:sample},'07004':{name:'오류',text:sample}}));
                refreshKoCards();
                return {text:koCard('09002').text,source:koCardSource('09002'),
                    protected:koCard('07004').text===before && koCardSource('07004')==='verified',
                    idempotent:normalizeImportedKoText(normalized)===normalized,
                    unchanged:normalizeImportedKoText(unchanged)};
            } finally {
                if(saved===null)localStorage.removeItem(KO_IMPORTED_KEY);
                else localStorage.setItem(KO_IMPORTED_KEY,saved);
                refreshKoCards();
            }
        }""")
        self.assertEqual(result["text"], "Rhino · Ultron · Green Goblin · Norman Osborn · Thunderball · Piledriver · Red Skull · Crossbones · Taskmaster · Magneto · Thanos · Madame Hydra · Doctor Octopus · Mysterio · Vulture · Shocker · Sandman · Scorpion · Electro · Tombstone · Tiger Shark · Radioactive Man · Melter · Baron Zemo · Baron Mordo · Dormammu · Proxima Midnight · Cull Obsidian · Corvus Glaive · Ebony Maw · Ronan의 · Klaw · Bulldozer의 · Wrecker · Whirlwind · M.O.D.O.K.")
        self.assertEqual(result["source"], "imported")
        self.assertTrue(result["protected"])
        self.assertTrue(result["idempotent"])
        self.assertEqual(result["unchanged"], "독, 전갈, 모래 인간, 클로, 캉, 칸, 로난드, 불도저로 길을 밀다, 고블린 글라이더, 하이드라 군인, 일렉트로닉")

    def test_ko_imported_rule_terms_batch_four(self):
        self.goto("/main")
        result = self.page.evaluate("""async () => {
            const {normalizeImportedKoText,normalizeImportedKoTerms}=await import('/public/js/marvel/ko-glossary.js');
            const {KO_IMPORTED_KEY,cleanImportedCards}=await import('/public/js/marvel/ko-local.js');
            const {koCard,koCardSource,refreshKoCards}=await import('/public/js/marvel/ko-cards.js');
            const sample="임시. 일시적. 임시 키워드를 잃습니다. 조우 버린 더미에서 카드 2장. 승점 구역 구역. 조종 하에. 정신 자원(정신력), 물리 자원(물리력), 와일드 자원(만능), 에너지 자원(에너지). 강화 아이콘(강화 아이콘), 위기 아이콘(위기 아이콘), 가속 아이콘(가속 아이콘), 수렁 아이콘(수렁 아이콘), 증폭 아이콘(증폭 아이콘). 팀워크 (다크 라이더스).";
            const unchanged="임시 카드가 있습니다. 강인. 강인함 상태 카드. 영속. 반격 2. 교란 X. 진척 3. 승점 0. 그러고 나서, 그리고, 대신. 물리력물리력 자원. 버린 조우 더미.";
            const saved=localStorage.getItem(KO_IMPORTED_KEY);
            const before=koCard('01001a').text;
            try {
                const clean=cleanImportedCards({'09002':{name:'Wong',text:sample},'01001a':{name:'오류',text:sample},
                    '45180a':{name:'임무',text:'정신 자원([mental])마다 위협을 2만큼 놓습니다. 강화 아이콘([boost])을 무시합니다.'}});
                localStorage.setItem(KO_IMPORTED_KEY,JSON.stringify(clean));refreshKoCards();
                const normalized=normalizeImportedKoText(sample);
                return {text:koCard('09002').text,source:koCardSource('09002'),
                    realStyle:koCard('45180a').text,
                    protected:koCard('01001a').text===before && koCardSource('01001a')==='verified',
                    unchanged:normalizeImportedKoTerms(unchanged),
                    discardPiles:['조우 버린 더미','조우 버린 카드 더미','버린 조우 더미','당신의 버린 더미','버린 카드 더미'].map(normalizeImportedKoText),
                    idempotent:normalizeImportedKoText(normalized)===normalized};
            } finally {
                if(saved===null)localStorage.removeItem(KO_IMPORTED_KEY);
                else localStorage.setItem(KO_IMPORTED_KEY,saved);
                refreshKoCards();
            }
        }""")
        self.assertEqual(result["text"], "순간. 순간. 순간 키워드를 잃습니다. 버린 조우 더미에서 카드 2장. 승점 구역. 조종하에. 정신력 자원, 물리력 자원, 만능 자원, 에너지 자원. 강화 아이콘, 위기 아이콘, 가속 아이콘, 수렁 아이콘, 증폭 아이콘. 팀워크(다크 라이더스).")
        self.assertEqual(result["source"], "imported")
        self.assertEqual(result["realStyle"], "정신력 자원마다 위협을 2만큼 놓습니다. 강화 아이콘을 무시합니다.")
        self.assertEqual(result["discardPiles"], ["버린 조우 더미","버린 조우 더미","버린 조우 더미","당신의 버린 카드 더미","버린 카드 더미"])
        self.assertTrue(result["protected"])
        self.assertTrue(result["idempotent"])
        self.assertEqual(result["unchanged"], "임시 카드가 있습니다. 강인. 강인함 상태 카드. 영속. 반격 2. 교란 X. 진척 3. 승점 0. 그러고 나서, 그리고, 대신. 물리력물리력 자원. 버린 조우 더미.")

    def test_ko_doctor_strange_physical_faces(self):
        self.goto("/main")
        result=self.page.evaluate("""async () => {
            const {koCard,koCardSource,refreshKoCards}=await import('/public/js/marvel/ko-cards.js');
            const {KO_IMPORTED_KEY}=await import('/public/js/marvel/ko-local.js');
            const {koLabel}=await import('/public/js/marvel/ko-game.js');
            const ids=["09001a","09001b","09003","09005","09009","09029","09031"];
            const saved=localStorage.getItem(KO_IMPORTED_KEY);
            try {
                localStorage.setItem(KO_IMPORTED_KEY,JSON.stringify(Object.fromEntries(ids.map(id=>[id,{name:'잘못된 이름',text:'잘못된 효과'}]))));
                refreshKoCards();
                return {cards:ids.map(id=>[koCard(id).name,koCard(id).text,koCardSource(id)]),
                    labels:['Spell Mastery','Natural Talent','Invocation Deck'].map(koLabel)};
            } finally {
                if(saved===null)localStorage.removeItem(KO_IMPORTED_KEY);
                else localStorage.setItem(KO_IMPORTED_KEY,saved);
                refreshKoCards();
            }
        }""")
        self.assertEqual(result["cards"], [["Doctor Strange","주문 숙달 - 행동: Doctor Strange를 소진하고 비술 덱 맨 위 1장의 비용을 지불 → 그 카드의 \"특수\" 능력을 해결.","verified"],["Stephen Strange","Stephen Strange는 비술 덱을 가지고 게임을 시작합니다(동봉된 규칙 참조).\n천부적 재능 - 행동: 비술 덱 맨 위에서 카드 1장을 버립니다(페이즈마다 1회 제한).","verified"],["영적 투영","히어로 행동(저지): 음모 하나를 선택 → 그 음모에서 위협을 3만큼 제거하고 조우 덱 맨 위 1장을 살펴봄. 살펴본 카드에 있는 강화 아이콘마다 선택한 음모에서 위협을 추가로 1만큼 제거.","verified"],["미스틱 아츠의 달인","히어로 행동: 비술 덱 맨 위 1장의 인쇄된 비용을 지불 → 그 카드의 \"특수\" 능력을 해결. 그러고 나서 그 카드를 다시 비술 덱 맨 위에 앞면으로 놓음.","verified"],["공중부양 망토","당신은 공중 특성을 얻습니다.\n히어로 행동: 공중부양 망토를 소진 → Doctor Strange를 준비.","verified"],["다크 디멘션 차원 연결","공개될 때: 이 음모 아래에 비술 덱 맨 위 1장을 뒷면으로 놓습니다.\n격파될 때: 이 카드 아래에 있는 비술 카드를 비술 덱에 섞어 넣습니다.","verified"],["최면","공개될 때 (일상): 당신의 손에서 가장 비용이 높은 카드 1장을 버립니다. 그 카드에 인쇄된 비용만큼 주요 음모에 위협을 놓습니다.\n공개될 때 (히어로): 당신의 손에서 가장 비용이 높은 카드 1장을 버립니다. 당신은 그 카드에 인쇄된 비용만큼 피해를 입습니다.","verified"]])
        self.assertEqual(result["labels"], ["주문 숙달","천부적 재능","비술 덱"])

    def test_ko_ms_marvel_physical_faces(self):
        self.goto("/main")
        result=self.page.evaluate("""async () => {
            const {koCard,koCardSource,refreshKoCards}=await import('/public/js/marvel/ko-cards.js');
            const {KO_IMPORTED_KEY}=await import('/public/js/marvel/ko-local.js');
            const {koLabel}=await import('/public/js/marvel/ko-game.js');
            const ids=['05001a','05001b'];
            const saved=localStorage.getItem(KO_IMPORTED_KEY);
            try {
                localStorage.setItem(KO_IMPORTED_KEY,JSON.stringify(Object.fromEntries(ids.map(id=>[id,{name:'오류',text:'잘못된 효과'}]))));
                refreshKoCards();
                return {cards:ids.map(id=>[koCard(id).name,koCard(id).text,koCardSource(id)]),
                    labels:['Morphogenetics','Teen Spirit'].map(koLabel)};
            } finally {
                if(saved===null)localStorage.removeItem(KO_IMPORTED_KEY);
                else localStorage.setItem(KO_IMPORTED_KEY,saved);
                refreshKoCards();
            }
        }""")
        self.assertEqual(result["cards"], [["Ms. Marvel","신체 변형 - 반응: 당신이 공격이나 저지, 방어 이벤트를 플레이한 후, Ms. Marvel을 소진 → 그 이벤트를 당신의 손으로 되돌림.","verified"],["Kamala Khan","십대 감성 - 행동: Ms. Marvel 카드가 버려질 때까지 당신의 덱 맨 위 카드를 버립니다. 그러고 나서 그 카드를 당신의 손에 더합니다(라운드마다 1회 제한).","verified"]])
        self.assertEqual(result["labels"], ["신체 변형","십대 감성"])

    def test_ko_klaw_ghost_spider_physical_faces(self):
        self.goto("/main")
        result=self.page.evaluate("""async () => {
            const {koCard,koCardSource,refreshKoCards}=await import('/public/js/marvel/ko-cards.js');
            const {KO_IMPORTED_KEY}=await import('/public/js/marvel/ko-local.js');
            const {koLabel}=await import('/public/js/marvel/ko-game.js');
            const ids=['01113','27001a'];
            const saved=localStorage.getItem(KO_IMPORTED_KEY);
            try {
                localStorage.setItem(KO_IMPORTED_KEY,JSON.stringify(Object.fromEntries(ids.map(id=>[id,{name:'오류',text:'잘못된 효과'}]))));
                refreshKoCards();
                return {cards:ids.map(id=>[koCard(id).name,koCard(id).text,koCardSource(id)]),
                    label:koLabel('Dizzying Reflexes')};
            } finally {
                if(saved===null)localStorage.removeItem(KO_IMPORTED_KEY);
                else localStorage.setItem(KO_IMPORTED_KEY,saved);
                refreshKoCards();
            }
        }""")
        self.assertEqual(result["cards"], [["Klaw","★ 강제 난입: Klaw가 공격할 때, 이번 활성화에서 Klaw에게 강화 카드 1장을 추가로 줍니다.","verified"],["Ghost-Spider","아찔한 반사신경 - 반응: 당신이 이벤트의 \"난입\" 또는 \"반응\" 능력을 해결한 후, Ghost-Spider를 준비합니다. (페이즈마다 1회 제한.)","verified"]])
        self.assertEqual(result["label"], "아찔한 반사신경")

    def test_ko_hydra_physical_cards(self):
        self.goto("/main")
        result=self.page.evaluate("""async () => {
            const {koCard,koCardSource,refreshKoCards}=await import('/public/js/marvel/ko-cards.js');
            const {KO_IMPORTED_KEY}=await import('/public/js/marvel/ko-local.js');
            const ids=['01180','01181'];
            const saved=localStorage.getItem(KO_IMPORTED_KEY);
            try {
                localStorage.setItem(KO_IMPORTED_KEY,JSON.stringify(Object.fromEntries(ids.map(id=>[id,{name:'오류',text:'잘못된 효과'}]))));
                refreshKoCards();
                return ids.map(id=>[koCard(id).name,koCard(id).text,koCardSource(id)]);
            } finally {
                if(saved===null)localStorage.removeItem(KO_IMPORTED_KEY);
                else localStorage.setItem(KO_IMPORTED_KEY,saved);
                refreshKoCards();
            }
        }""")
        self.assertEqual(result, [["하이드라 군단","공개될 때: Madame Hydra가 플레이 영역에 없다면, 조우 덱과 버린 조우 더미에서 Madame Hydra를 찾아 당신과 교전 중인 채로 플레이 영역에 내려놓습니다. 그러고 나서 조우 덱을 섞습니다. 플레이 영역에 있는 하이드라 적마다 이 음모에 위협을 2만큼 추가로 놓습니다.","verified"],["Madame Hydra","Madame Hydra는 하이드라 군단 부가 음모가 플레이 영역에 있는 한 피해를 입을 수 없습니다.\n★ 강제 반응: Madame Hydra가 암약하거나 공격한 후, 하이드라 군단 부가 음모에 위협을 2만큼 놓습니다.","verified"]])

    def test_ko_verified_trait_labels(self):
        self.goto("/main")
        result = self.page.evaluate("""async () => {
            const {koTraitLabel,verifiedKoTraits}=await import('/public/js/marvel/ko-traits.js');
            return {count:Object.keys(verifiedKoTraits).length,
                verified:['t_aerial','t_tech','t_skill','t_avenger','t_defender','t_s.h.i.e.l.d','S.H.I.E.L.D.','t_hero_for_hire','t_genius','t_mystic','t_spell','t_thwart','t_artifact','t_champion','t_inhuman','t_defense','t_masters_of_evil','t_web-warrior','t_elite','t_hydra'].map(koTraitLabel),
                pending:['t_x-men','t_guardian','t_mutant','t_future_trait','constructor'].map(koTraitLabel)};
        }""")
        self.assertEqual(result["count"], 31)
        self.assertEqual(result["verified"], ["공중","과학","기술","AVENGER","DEFENDER","S.H.I.E.L.D.","S.H.I.E.L.D.","용병 히어로","천재","신비술사","주문","저지","유물","CHAMPION","INHUMAN","방어","MASTERS OF EVIL","WEB-WARRIOR","간부","하이드라"])
        self.assertEqual(result["pending"], ["X-MEN","GUARDIAN","MUTANT","FUTURE TRAIT","CONSTRUCTOR"])

    def test_ko_rule_trait_inventory(self):
        self.goto("/main")
        data=json.loads((Path(__file__).resolve().parents[2] / "data" / "cards.json").read_text(encoding="utf-8"))
        actual=sorted({trait for pack in data.values() if isinstance(pack,list)
                       for card in pack if isinstance(card,dict)
                       for trait in (card.get("traits") or [])})
        result=self.page.evaluate("""async (actual) => {
            const {koTraitLabel,koTraitSource,verifiedKoTraits,ruleKoTraits,pendingKoTraits} =
                await import('/public/js/marvel/ko-traits.js');
            const verified=Object.keys(verifiedKoTraits), rule=Object.keys(ruleKoTraits),
                pending=Object.keys(pendingKoTraits);
            const all=[...verified,...rule,...pending];
            return {counts:[verified.length,rule.filter(t=>ruleKoTraits[t]===t).length,
                rule.filter(t=>ruleKoTraits[t]!==t).length,pending.length],
                missing:actual.filter(t=>!all.includes(t)),
                stale:all.filter(t=>!actual.includes(t)),
                overlap:all.length-new Set(all).size,
                wrongVerified:verified.filter(t=>koTraitLabel(t)!==verifiedKoTraits[t]||koTraitSource(t)!=='verified'),
                wrongRule:rule.filter(t=>koTraitLabel(t)!==ruleKoTraits[t]||koTraitSource(t)!=='rule'),
                wrongPending:pending.filter(t=>koTraitLabel(t)!==t||koTraitSource(t)!=='pending'),
                labels:['t_x-men','t_mutant','t_black_order','t_guardian','t_outlaw','t_weapon','t_hydra','t_invocation','t_chase','t_trap','t_psionic','constructor','future_trait'].map(koTraitLabel),
                sources:['t_x-men','t_mutant','t_hydra','t_psionic','constructor','future_trait'].map(koTraitSource)};
        }""", actual)
        self.assertEqual(result["counts"], [31,55,128,23])
        for key in ["missing","stale","wrongVerified","wrongRule","wrongPending"]:
            self.assertEqual(result[key], [], key)
        self.assertEqual(result["overlap"],0)
        self.assertEqual(result["labels"], ["X-MEN","MUTANT","BLACK ORDER","GUARDIAN","무법자","무기","하이드라","비술","추격!","함정!","PSIONIC","CONSTRUCTOR","FUTURE TRAIT"])
        self.assertEqual(result["sources"], ["rule","rule","verified","pending","unknown","unknown"])

    def test_ko_bundled_module(self):
        self.goto("/main")
        result = self.page.evaluate("""async () => {
            const {bundledKo} = await import('/public/js/marvel/ko-bundled.js');
            const {koCard, bundledKoCount} = await import('/public/js/marvel/ko-cards.js');
            return {count:bundledKoCount, size:Object.keys(bundledKo).length,
                core:koCard('01001a').name, sample:koCard('03001a')?.text};
        }""")
        self.assertEqual(result["count"], result["size"])
        self.assertEqual(result["core"], "Spider-Man")
        if result["count"]:
            self.assertGreaterEqual(result["count"], 250)
            self.assertRegex(result["sample"], "[가-힣]")

    def test_ko_library_import_filter(self):
        # Prevent a real asynchronous download from racing the synthetic cache.
        self.page.route('https://raw.githubusercontent.com/**', lambda route: route.abort())
        self.goto("/main")
        result = self.page.evaluate("""async () => {
            const m = await import('/public/js/marvel/ko-local.js');
            const c = m.mergeKoPack([
                {code:'03001a',name:'Captain America',text:'<b>행동</b>: 카드 1장. [mental]'},
                {code:'03002',name:'English',text:'English only'},
                {code:'03003',name:'Not in engine',text:'번역'},
                {code:'04001a',name:'Other pack',text:'번역'}
            ], new Set(['03001a','03002','04001a']), '03');
            const {koCard,koCardSource,refreshKoCards} = await import('/public/js/marvel/ko-cards.js');
            localStorage.setItem(m.KO_CACHE_KEY,JSON.stringify({rev:m.KO_SOURCE_REV,cards:c}));
            refreshKoCards();
            return {ids:Object.keys(c), name:koCard('03001a')?.name, text:koCard('03001a')?.text,
                    source:koCardSource('03001a'), draft:koCard('27002')?.name, goblin:koCard('02033')?.name, core:koCard('01001a')?.name};
        }""")
        self.assertEqual(result["ids"], ["03001a"])
        self.assertEqual(result["name"], "Captain America")
        # A real offline module has priority over imported fixtures.
        if result["text"] != "행동: 카드 1장. 정신력":
            self.assertRegex(result["text"], "[가-힣]")
        self.assertEqual(result["source"], "community")
        self.assertEqual(result["draft"], "고스트 킥")
        self.assertEqual(result["goblin"], "고블린 글라이더")
        self.assertEqual(result["core"], "Spider-Man")

    def test_ko_core_dictionary(self):
        self.goto("/main")
        result = self.page.evaluate("""async () => {
            const {koCard, koCards} = await import('/public/js/marvel/ko-cards.js');
            return {count:Object.keys(koCards).filter(id=>id.startsWith('01')).length, hero:koCard('01001a').name,
                    name:koCard('01005').name, text:koCard('01005').text,
                    unknown:koCard('99999') === undefined};
        }""")
        self.assertEqual(result["count"], 59)
        self.assertEqual(result["hero"], "Spider-Man")
        self.assertEqual(result["name"], "거미줄 날아차기")
        self.assertIn("피해 8", result["text"])
        self.assertTrue(result["unknown"])

    def test_ko_wrecking_crew_physical_schemes(self):
        self.goto("/main")
        result=self.page.evaluate("""async () => {
            const {koCard,koCardSource,refreshKoCards}=await import('/public/js/marvel/ko-cards.js');
            const {KO_IMPORTED_KEY}=await import('/public/js/marvel/ko-local.js');
            const ids=["07019","07034","07048"];
            const saved=localStorage.getItem(KO_IMPORTED_KEY);
            try {
                localStorage.setItem(KO_IMPORTED_KEY,JSON.stringify(Object.fromEntries(ids.map(id=>[id,{name:'오류',text:'Wrecker의 부가 음모'}]))));
                refreshKoCards();
                return ids.map(id=>[koCard(id).name,koCard(id).text,koCardSource(id)]);
            } finally {
                if(saved===null)localStorage.removeItem(KO_IMPORTED_KEY);
                else localStorage.setItem(KO_IMPORTED_KEY,saved);
                refreshKoCards();
            }
        }""")
        self.assertEqual(result, [["천둥강타","Thunderball의 부가 음모\nThunderball이 플레이 영역에 있는 한, 이 카드는 플레이 영역을 떠날 수 없습니다.\n감마 블래스트 - 강제 반응: 이 카드에 위협을 놓은 후, 이 카드에 놓인 위협이 10 이상이라면 모든 아군 캐릭터를 기절시킵니다. 이 음모에서 위협을 3만큼만 남기고 모두 제거합니다.","verified"],["강화하다!","Piledriver의 부가 음모\nPiledriver가 플레이 영역에 있는 한, 이 카드는 플레이 영역을 떠날 수 없습니다.\n파일 드라이브 - 강제 반응: 이 카드에 위협을 놓은 후, 이 카드에 놓인 위협이 10 이상이라면 각 플레이어는 자신이 조종하는 업그레이드나 지원 중 비용이 가장 높은 카드를 버립니다. 이 음모에서 위협을 3만큼만 남기고 모두 제거합니다.","verified"],["길을 비켜라","Bulldozer의 부가 음모\nBulldozer가 플레이 영역에 있는 한, 이 카드는 플레이 영역을 떠날 수 없습니다.\n돌격! - 강제 반응: 이 카드에 위협을 놓은 후, 이 카드에 놓인 위협이 10 이상이라면 각 플레이어는 반드시 자신의 덱 맨 위 10장을 버려야 합니다. 이 음모에서 위협을 3만큼만 남기고 모두 제거합니다.","verified"]])

    def test_ko_wrecking_crew(self):
        self.goto("/main")
        result = self.page.evaluate("""async () => {
            const {koCard,koCardSource} = await import('/public/js/marvel/ko-cards.js');
            const ids = ['07001a','07001b',...Array.from({length:58},(_,i)=>String(i+7002).padStart(5,'0'))];
            return {missing:ids.filter(id=>!koCard(id)?.text || !/[가-힣]/.test(koCard(id).text)),
                    verified:ids.filter(id=>koCardSource(id)==='verified').sort(),
                    titles:['07019','07034','07048'].map(id=>koCard(id).name),
                    names:['07002','07017','07032','07046'].map(id=>koCard(id).name)};
        }""")
        self.assertEqual(result["missing"], [])
        self.assertEqual(result["verified"], ["07001a","07001b","07004","07019","07034","07048"])
        self.assertEqual(result["titles"], ["천둥강타","강화하다!","길을 비켜라"])
        self.assertEqual(result["names"], ["Wrecker","Thunderball","Piledriver","Bulldozer"])

    def test_apk_update_refreshes_ui_and_deck_server(self):
        root=Path(__file__).resolve().parents[2]
        source=(root/'mobile/android/app/src/main/java/io/github/kkhos/marvellcg/MainActivity.java').read_text(encoding='utf-8')
        gradle=(root/'mobile/android/app/build.gradle').read_text(encoding='utf-8')
        self.assertIn('UI_REVISION = "apk-" + BuildConfig.VERSION_CODE',source)
        self.assertIn('BuildConfig.BUNDLE_REVISION',source)
        self.assertIn("buildConfigField 'String', 'BUNDLE_REVISION'",gradle)
        self.assertIn("System.getenv('GITHUB_SHA')",gradle)
        self.assertIn("System.getenv('GITHUB_RUN_ID')",gradle)
        self.assertIn("System.getenv('GITHUB_RUN_ATTEMPT')",gradle)
        self.assertGreaterEqual(int(re.search(r'versionCode\s+(\d+)',gradle).group(1)),96)
        self.assertIn('oldUiMarkers',source)
        policy=(root/'mobile/android/app/src/main/java/io/github/kkhos/marvellcg/BundleUpdatePolicy.java').read_text(encoding='utf-8')
        # The unpacker delegates its allowlist to the shared policy. Assert
        # both delegation and inclusion of every member of the damage stream.
        self.assertIn('uiOnly && !BundleUpdatePolicy.shouldRefresh(entry.getName())',source)
        self.assertIn('path.startsWith("assets/sounds/")',policy)
        self.assertIn('path.startsWith("public/")',policy)
        for path in ('game/message/message.py',
                     'engine/device/web/server/server_get.py',
                     'game/world/world_render.py',
                     'game/render/descriptor/world.py',
                     'game/render/to_descriptor.py'):
            self.assertIn(f'case "{path}":',policy)
        for sender in ('card','damage','enemy','round','scheme','unit'):
            self.assertIn(f'case "game/message/sender/sender_{sender}.py":',policy)
        self.assertIn('buildConfig true',gradle)
        self.assertIn('new File(parent, "__pycache__")',source)

    def test_deck_editor_no_null_growth(self):
        self.goto("/deck")
        self.assertEqual(self.page.evaluate("document.characterSet"), "UTF-8")
        for action in ("저장", "플레이"):
            expect(self.page.get_by_role("button", name=action, exact=True)).to_have_count(1)
            expect(self.page.locator("#deck-toolbar").get_by_role("button", name=action, exact=True)).to_be_visible()
            expect(self.page.locator(f"#deck-footer input[value=\"{action}\"]")).to_be_hidden()
        expect(self.page.locator("#deck-footer").get_by_role("button", name="내보내기", exact=True)).to_be_visible()
        self.page.wait_for_function("window.cardStatistics && window.cardPreview", timeout=90000)
        self.page.evaluate("""async () => {
            hero_data=await getHeroJson('captain_america');
            hero_data.player_deck.push(null,'null','undefined');
            showDeckCards();
        }""")
        main=self.page.locator('#player_deck_images > .image-div')
        side=self.page.locator('#side_deck_images > .image-div')
        expect(main).to_have_count(25)
        expect(main.first.locator('[data-deck-action]')).to_have_count(3)
        expect(main.first.locator('[data-deck-action=move]')).to_have_attribute('aria-label','메인/사이드 덱 이동')
        expect(main.first.locator('[data-deck-action=add]')).to_have_attribute('aria-label','카드 1장 추가')
        expect(main.first.locator('[data-deck-action=remove]')).to_have_attribute('aria-label','카드 1장 제거')
        for _ in range(3):
            self.page.evaluate("""() => {
                const main=document.getElementById('player_deck_images');
                const side=document.getElementById('side_deck_images');
                side.append(main.firstElementChild);updatePeekedCardsString();
                main.prepend(side.firstElementChild);updatePeekedCardsString();
            }""")
        expect(main).to_have_count(25)
        expect(side).to_have_count(0)
        # Exercise the real touch Sortable path, not just DOM moves.
        self.page.locator('#main-deck-section').evaluate(
            "(el) => { el.scrollIntoView({block:'start'}); window.scrollBy(0,-90); }")
        before = self.page.evaluate("hero_data.player_deck.slice()")
        handle = main.first.locator('.deck-drag-handle')
        handle.scroll_into_view_if_needed()
        source = handle.bounding_box()
        target = main.nth(2).bounding_box()
        self.assertIsNotNone(source)
        self.assertIsNotNone(target)
        sx, sy = source['x']+source['width']/2, source['y']+source['height']/2
        tx, ty = target['x']+target['width']*.8, target['y']+target['height']/2
        cdp = self.context.new_cdp_session(self.page)
        try:
            cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':sx,'y':sy}]})
            self.page.wait_for_timeout(180)
            for i in range(1,13):
                cdp.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':sx+(tx-sx)*i/12,'y':sy+(ty-sy)*i/12}]})
                self.page.wait_for_timeout(25)
            cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
        finally:
            cdp.detach()
        self.page.wait_for_function("before => JSON.stringify(hero_data.player_deck) !== JSON.stringify(before)", arg=before)
        self.assertCountEqual(self.page.evaluate("hero_data.player_deck"),before)
        expect(main).to_have_count(25)
        # Simulate an unexpected duplicate left by a drag implementation.
        self.page.evaluate("""() => {
            beginDeckDrag();
            const zone=document.getElementById('player_deck_images');
            zone.append(zone.firstElementChild.cloneNode(true));
            finishDeckDrag();
        }""")
        expect(main).to_have_count(25)
        self.assertCountEqual(self.page.evaluate("hero_data.player_deck"),before)
        main.first.locator('[data-deck-action=move]').tap()
        expect(main).to_have_count(24)
        expect(side).to_have_count(1)
        side.first.locator('[data-deck-action=move]').tap()
        expect(main).to_have_count(25)
        main.first.locator('[data-deck-action=add]').tap()
        expect(main).to_have_count(26)
        main.first.locator('[data-deck-action=remove]').tap()
        expect(main).to_have_count(25)
        state=self.page.evaluate("""() => ({ids:hero_data.player_deck,side:hero_data.side_deck,
            fixed:hero_data.hero_deck.length,slots:document.getElementById('slots').value})""")
        self.assertEqual(len(state['ids']),25)
        self.assertEqual(state['side'],[])
        self.assertEqual(state['fixed'],15)
        self.assertNotIn('null',state['slots'])
        self.assertTrue(all(re.fullmatch(r'\d{5}[a-z]?',id) for id in state['ids']))
        self.assertEqual(self.errors,[])

    def test_my_deck_persistence_and_invalid_slots(self):
        self.goto("/deck")
        self.page.wait_for_function("window.cardStatistics && window.cardPreview", timeout=90000)
        # Mock a real MarvelCDB response, including corrupt IDs and counts.
        self.page.route("https://marvelcdb.com/api/public/decklist/12345.json", lambda route: route.fulfill(
            json={"name":"테스트 덱","hero_name":"Captain America","hero_code":"03001a",
                  "slots":{"03011":2,"03012":1,"null":10,"undefined":5,"03013":-1}},
            headers={"Access-Control-Allow-Origin":"*"}))
        self.page.evaluate("""() => {
            document.getElementById('deck_id').value='12345';
            getDeck(false);
        }""")
        main=self.page.locator('#player_deck_images > .image-div')
        expect(main).to_have_count(3)
        self.page.locator('#deck-name').fill('테스트 덱')
        self.page.evaluate("saveDeck()")
        self.page.wait_for_function("new URLSearchParams(location.search).has('saved')")
        key=self.page.evaluate("new URLSearchParams(location.search).get('saved')")
        self.addCleanup(lambda: (Path(__file__).resolve().parents[2]/'deck'/(key+'.json')).unlink(missing_ok=True))
        expect(self.page.locator('#deck-save-status')).to_have_text('My Deck 저장 완료', timeout=90000)
        expect(main).to_have_count(3)
        saved=self.context.request.get(BASE+'/get_hero_json?'+key).json()
        self.assertEqual(saved['name'],'테스트 덱')
        self.assertEqual(saved['player_deck'],['03011','03011','03012'])
        self.assertTrue(any(key+'.json' in path for path in self.context.request.get(BASE+'/list_deck').json()))
        self.assertEqual(self.errors,[])

    def test_save_slot_delete_confirmation(self):
        # Only the isolated CI checkout gets a synthetic save file.
        fixture = Path(__file__).resolve().parents[2] / "save_3.json"
        self.assertFalse(fixture.exists(), "Do not overwrite an existing save")
        fixture.write_text("{}", encoding="utf-8")
        try:
            self.goto("/main")
            self.page.get_by_role("button", name="저장 게임", exact=True).tap()
            row = self.page.locator("#save-list > div").filter(has_text="저장 3")
            delete = row.get_by_role("button", name="삭제", exact=True)
            expect(delete).to_be_enabled()
            delete.tap()
            expect(self.page.locator("#save-delete-confirm")).to_be_visible()
            self.page.locator("#save-delete-cancel").tap()
            self.assertTrue(fixture.exists())
            delete.tap()
            self.page.locator("#save-delete-apply").tap()
            expect(self.page.locator("#save-status")).to_have_text("저장 게임을 삭제했습니다.")
            expect(delete).to_be_disabled()
            self.assertFalse(fixture.exists())
            self.assertEqual(self.errors, [])
        finally:
            fixture.unlink(missing_ok=True)

    def test_scenario_selection_and_preview(self):
        rhino = self.open_setup()
        self.assertEqual(self.page.locator("body").evaluate(
            "(el) => getComputedStyle(el).getPropertyValue('--mc-accent').trim()"), "#2e6b57")
        self.screenshot("scenario")
        expect(self.page.locator(".ml-header button")).to_have_count(0)
        self.assertEqual(self.page.get_by_role("button", name="시나리오 파일 가져오기").count(), 0)
        rhino.locator(".ml-preview-icon").tap()
        preview = self.page.locator("dialog.ml-card-preview")
        expect(preview).to_be_visible()
        image = preview.locator("img")
        expect(image).to_be_visible()
        self.page.wait_for_function("document.querySelector('.ml-card-preview img').naturalWidth > 0")
        self.bounds(image)
        self.assertTrue(self.page.evaluate("window.MarvelSetup.back()"))
        expect(preview).to_be_hidden()
        expect(self.page.locator(".ml-scenario-name")).to_have_text("Rhino")
        expert = self.page.locator('#set-content button[data-caption="Rhino"][data-mode="전문가"]').first
        expert.tap()
        expect(self.page.locator(".ml-scenario-mode")).to_have_text("전문가 모드")
        expect(self.page.locator(".ml-footer .ml-primary")).to_be_enabled()
        self.page.locator(".ml-footer .ml-primary").tap()
        expect(self.page.locator(".ml-steps")).to_have_text("2 / 3")
        self.assertTrue(self.page.evaluate("window.MarvelSetup.back()"))
        expect(self.page.locator(".ml-steps")).to_have_text("1 / 3")
        expect(self.page.locator(".ml-scenario-mode")).to_have_text("전문가 모드")
        self.assertEqual(self.errors, [])

    def test_landscape_setup_quick_and_advanced_settings(self):
        self.open_setup()
        self.page.locator(".ml-footer .ml-primary").tap()
        hero=self.page.locator(".ml-grid button.ml-tile:not([disabled])").filter(has_text=re.compile("Captain America",re.I)).first
        expect(hero).to_be_visible(timeout=90000)
        hero.tap()
        self.page.get_by_role("button",name="플레이어 1에 추가",exact=True).tap()
        self.page.locator(".ml-footer .ml-primary").tap()
        expect(self.page.locator(".ml-steps")).to_have_text("3 / 3")
        expect(self.page.locator("#ml-heroic-value")).to_have_text("끔")
        self.page.locator("#ml-heroic-plus").tap()
        expect(self.page.locator("#mode_heroic_slider")).to_have_value("1")
        expect(self.page.locator("#ml-heroic-value")).to_have_text("+1")
        self.page.locator("#ml-heroic-minus").tap()
        expect(self.page.locator("#mode_heroic_slider")).to_have_value("0")
        self.page.locator("#ml-skirmish-toggle").tap()
        expect(self.page.locator("#mode_skirmish")).to_be_checked()
        self.page.locator("#ml-skirmish-toggle").tap()
        expect(self.page.locator("#mode_skirmish")).not_to_be_checked()
        self.page.locator("#ml-difficulty-expert").tap()
        expect(self.page.locator("#ml-difficulty-expert")).to_have_attribute("aria-pressed","true")
        expect(self.page.locator(".ml-versus-team .ml-tile").last).to_contain_text("전문가 모드")
        self.page.locator("#ml-difficulty-normal").tap()
        expect(self.page.locator("#ml-difficulty-normal")).to_have_attribute("aria-pressed","true")
        for width,height in [(915,412),(740,360)]:
            self.page.set_viewport_size({"width":width,"height":height})
            for selector in ["#ml-heroic-plus","#ml-skirmish-toggle","#ml-open-advanced",".ml-footer .ml-primary"]:
                self.bounds(self.page.locator(selector))
            self.page.locator("#ml-open-advanced").tap()
            dialog=self.page.locator("#ml-advanced-dialog")
            expect(dialog).to_be_visible()
            self.page.locator("#seed_div").fill("42")
            for category,selector in [("규칙","#v18_timing"),("화면·알림","#statistics_notification"),("개발","#hide_bug_report")]:
                dialog.locator("nav").get_by_role("button",name=category,exact=True).tap()
                expect(self.page.locator(selector)).to_be_visible()
            self.assertTrue(self.page.evaluate("window.MarvelSetup.back()"))
            expect(dialog).to_be_hidden()
            expect(self.page.locator(".ml-steps")).to_have_text("3 / 3")
        self.assertEqual(self.errors, [])

    def test_card_browser_touch_preview(self):
        self.goto("/cards")
        card = self.page.locator(".image-div[data-card-id]:not(.not-implemented):visible").first
        expect(card).to_be_visible(timeout=90000)
        self.page.wait_for_function("""() => {
            const card = [...document.querySelectorAll('.image-div[data-card-id]:not(.not-implemented)')].find(e => e.getClientRects().length);
            return !!card?.querySelector('img')?.naturalWidth;
        }""", timeout=60000)
        card.tap()
        preview = self.page.locator("#preview")
        expect(preview).to_be_visible()
        self.page.wait_for_function("document.getElementById('preview-img').naturalWidth > 0")
        self.bounds(preview.locator("#preview-img"))
        self.screenshot("preview")
        preview.get_by_role("button", name="닫기 ×").tap()
        expect(preview).to_be_hidden()
        self.assertEqual(self.errors, [])

    def start_game(self):
        self.open_setup()
        self.page.locator(".ml-footer .ml-primary").tap()
        hero = self.page.locator(".ml-grid button.ml-tile:not([disabled])").filter(has_text=re.compile("Captain America", re.I)).first
        expect(hero).to_be_visible(timeout=90000)
        hero.tap()
        self.page.get_by_role("button", name="플레이어 1에 추가", exact=True).tap()
        self.page.locator(".ml-footer .ml-primary").tap()
        expect(self.page.locator(".ml-footer .ml-primary")).to_have_text("게임 시작")
        expect(self.page.locator(".ml-versus .ml-vs")).to_have_text("VS")
        expect(self.page.locator(".ml-versus-team .ml-tile")).to_have_count(2)
        # Same seed for repeatable hand and screenshots.
        self.page.locator("#ml-open-advanced").tap()
        self.page.locator("#seed_div").fill("42")
        self.page.locator("#ml-advanced-dialog").get_by_role("button",name="닫기 ×").tap()
        self.page.locator(".ml-footer .ml-primary").tap()
        self.page.wait_for_function("""() => window.Game?.world_descriptor &&
            window.Game.asking_players.length > 0 &&
            document.querySelectorAll('#player-all-hand-cards .card:not(.hide)').length > 0""", timeout=90000)
        expect(self.page.locator("#right-side-bar-handle")).to_be_visible()

    def wait_hand_images(self):
        # Ensure every rendered hand card has real decoded fixture artwork,
        # rather than only the purple selection border / red selection number.
        self.page.wait_for_function("""() => {
            const hand = [...document.querySelectorAll('#player-all-hand-cards .card:not(.hide)')];
            return hand.length >= 1 && hand.every(card => {
                const face = card.querySelector('.face');
                if (!face) return false;
                const style = getComputedStyle(face);
                const key = card.classList.contains('facedown') ? '--bg-image-false' : '--bg-image-true';
                const image = style.getPropertyValue(key);
                return image.includes('blob:') && getComputedStyle(face).visibility !== 'hidden';
            });
        }""", timeout=60000)

    def test_local_port_lifecycle(self):
        import subprocess
        import sys
        subprocess.run([sys.executable, "-c", "import socket\nimport unittest\n\nfrom engine.network.net_lib import NetLib\n\n\nclass PortLifecycleTests(unittest.TestCase):\n    def test_active_listener_and_recently_closed_listener(self):\n        host = \"127.0.0.1\"\n        with socket.socket() as listener:\n            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)\n            listener.bind((host, 0))\n            port = listener.getsockname()[1]\n            listener.listen(1)\n            self.assertFalse(NetLib.IsPortAvailable(host, port))\n            with socket.create_connection((host, port), timeout=2) as peer:\n                conn, _ = listener.accept()\n                with conn:\n                    conn.shutdown(socket.SHUT_WR)\n                    self.assertEqual(peer.recv(1), b\"\")\n                    peer.shutdown(socket.SHUT_WR)\n                    self.assertEqual(conn.recv(1), b\"\")\n        self.assertTrue(NetLib.IsPortAvailable(host, port))\n\nunittest.main()\n"], cwd=Path(__file__).resolve().parents[2], check=True)

    def test_setup_encounter_art_orientation(self):
        self.goto("/scene")
        self.page.wait_for_selector(".ml-shell")
        self.page.wait_for_selector("#modular-sets button img",state="attached",timeout=60000)
        # Exercise actual launcher mutation/annotation pipeline with native landscape art.
        self.page.evaluate("""() => {
            const b=document.createElement('button');
            b.id='test-landscape-encounter';
            const img=document.createElement('img'),c=document.createElement('canvas');
            c.width=176;c.height=127;const ctx=c.getContext('2d');ctx.fillStyle='#7b8551';ctx.fillRect(0,0,176,127);
            img.src=c.toDataURL('image/png');b.append(img);
            document.getElementById('modular-sets').append(b);
        }""")
        frame=self.page.locator("#test-landscape-encounter .ml-art-frame")
        expect(frame).to_have_class(re.compile("ml-landscape-frame"))
        result=frame.evaluate("""el=>{
            const img=el.querySelector('img'),s=getComputedStyle(el);
            return {ratio:s.aspectRatio,landscape:img.classList.contains('ml-landscape-art'),
                sideways:img.classList.contains('ml-legacy-sideways')};
        }""")
        self.assertEqual(result,{"ratio":"176 / 127","landscape":True,"sideways":False})

    def test_mobile_live_statistics_card_orientation(self):
        self.start_game()
        self.page.evaluate("""async () => {
            const url=performance.getEntriesByType('resource').find(e=>new URL(e.name).pathname==='/public/js/marvel/notify.js').name;
            const {Notify}=await import(url);
            const cardsUrl=performance.getEntriesByType('resource').find(e=>new URL(e.name).pathname==='/public/js/marvel/cards.js').name;
            const {Cards}=await import(cardsUrl);
            // Real Crimson Cowl catalog classification, not a guessed ID suffix.
            window.statisticsOrientationReady=()=>Cards.isLandscapeStatisticsCard('01137b');
            window.showStatisticsOrientation=()=>Notify.showStatistics('01137b','Resolve',1);
        }""")
        self.page.wait_for_function("window.statisticsOrientationReady()")
        # The card image endpoint uses the raw card ID; serve native Korean-style art.
        import base64
        native=self.page.evaluate("""() => {
            const c=document.createElement('canvas');c.width=176;c.height=127;
            const ctx=c.getContext('2d');ctx.fillStyle='#ad643d';ctx.fillRect(0,0,176,127);
            return c.toDataURL('image/png').split(',')[1];
        }""")
        self.page.route("**/01137b",lambda route:route.fulfill(status=200,content_type="image/png",body=base64.b64decode(native)))
        self.page.evaluate("window.showStatisticsOrientation()")
        art=self.page.locator(".noti .statistics-notify-art.landscape").last
        expect(art).to_have_attribute("data-art-orientation","landscape")
        result=art.evaluate("""el=>{
            const b=el.getBoundingClientRect(),i=el.querySelector('img').getBoundingClientRect();
            return {ratio:b.width/b.height,art:i.width/i.height};
        }""")
        self.assertAlmostEqual(result["ratio"],176/127,delta=.04)
        self.assertAlmostEqual(result["art"],176/127,delta=.04)
        self.assertEqual(self.errors, [])

    def test_mobile_statistics_card_orientation(self):
        self.start_game()
        self.page.evaluate("""async () => {
            const url=performance.getEntriesByType('resource').find(e=>new URL(e.name).pathname==='/public/js/marvel/game.js').name;
            const {statisticsCardThumbnail}=await import(url);
            const make=(w,h)=>{
                const canvas=document.createElement('canvas');canvas.width=w;canvas.height=h;
                const ctx=canvas.getContext('2d');
                ctx.fillStyle='#bd8b43';ctx.fillRect(0,0,w,h);
                ctx.fillStyle='#225f8a';ctx.fillRect(0,0,w/3,h/3);
                return canvas.toDataURL('image/png');
            };
            const table=document.getElementById('session-statistics');
            table.replaceChildren();
            const body=table.createTBody();
            for(const [id,src,landscape] of [
                ['native',make(176,127),true],
                ['legacy',make(127,176),true],
                ['portrait',make(127,176),false]
            ]) {
                const row=body.insertRow();
                const frame=statisticsCardThumbnail(src,landscape);
                frame.id='stats-art-'+id;
                row.insertCell().append(frame);
                row.insertCell().textContent='1';
            }
        }""")
        for name,orientation in [('native','landscape'),('legacy','portrait'),('portrait','portrait')]:
            expect(self.page.locator('#stats-art-'+name)).to_have_attribute('data-art-orientation',orientation)
        result=self.page.evaluate("""() => {
            const read=id=>{
                const frame=document.getElementById('stats-art-'+id);
                const img=frame.querySelector('img');
                const rect=img.getBoundingClientRect(), box=frame.getBoundingClientRect();
                const m=new DOMMatrixReadOnly(getComputedStyle(img).transform);
                return {width:rect.width,height:rect.height,frameWidth:box.width,frameHeight:box.height,rotated:Math.abs(m.b)>.9};
            };
            return ['native','legacy','portrait'].map(read);
        }""")
        native,legacy,portrait=result
        for card in (native,legacy):
            self.assertGreater(card['width'],card['height'])
            self.assertAlmostEqual(card['width']/card['height'],176/127,delta=.03)
            self.assertAlmostEqual(card['width'],card['frameWidth'],delta=1)
            self.assertAlmostEqual(card['height'],card['frameHeight'],delta=1)
        self.assertFalse(native['rotated'])
        self.assertTrue(legacy['rotated'])
        self.assertFalse(portrait['rotated'])
        self.assertLess(portrait['width'],portrait['height'])
        self.assertEqual(self.errors, [])

    def test_mobile_diagnostic_export(self):
        self.start_game()
        self.page.locator("#right-side-bar-handle").tap()
        self.page.locator("#mobile-export-diagnostics").tap()
        dialog=self.page.locator("#mobile-diagnostic-dialog")
        expect(dialog).to_be_visible()
        result=self.page.evaluate("""async () => {
            const url=performance.getEntriesByType('resource').find(e=>new URL(e.name).pathname==='/public/js/marvel/diagnostic-report.js').name;
            const {DiagnosticReport:D}=await import(url);
            for(let i=0;i<220;i++)D.record('test',i);
            D.error('test-error','diagnostic');
            const report=await D.collect('터치 먹통',false);
            return {schema:report.schema,note:report.note,events:report.events.length,
                last:report.events.at(-1).kind,errors:report.errors.some(e=>e.kind==='test-error'),
                state:!!report.state,world:!!report.last_world,omitted:report.replay_omitted};
        }""")
        self.assertEqual(result,{"schema":1,"note":"터치 먹통","events":200,"last":"test-error",
            "errors":True,"state":True,"world":True,"omitted":True})
        self.page.evaluate("window.MarvelTouch.back()")
        expect(dialog).to_be_hidden()
        expect(self.page.locator("#mobile-settings-dialog")).to_be_visible()
        self.assertEqual(self.errors, [])

    def test_mobile_game_over_layout(self):
        self.start_game()
        # Render a deterministic result without ending the actual server game.
        self.page.evaluate("""async () => {
            // Use the same versioned module instance already initialized by marvel.js.
            const url = performance.getEntriesByType('resource')
                .find(e => new URL(e.name).pathname === '/public/js/marvel/message.js')?.name;
            if (!url) throw new Error('Game message module not loaded');
            const {Message} = await import(url);
            Message.showGameOverMessage('The Main Scheme was Completed (The Break-In!)');
            const table = document.getElementById('session-statistics');
            table.replaceChildren();
            const header = table.createTHead().insertRow();
            for (const label of ['카드','준 피해','받은 피해','제거한 위협','플레이 영역 진입 횟수']) {
                const th = document.createElement('th'); th.textContent = label; header.append(th);
            }
            const body = table.createTBody();
            for (let i=0; i<25; i++) {
                const row = body.insertRow();
                for (let j=0; j<5; j++) row.insertCell().textContent = String(i+j);
            }
        }""")
        expect(self.page.locator("#game-over-text-2")).to_have_text("주요 음모가 달성되었습니다 (The Break-In!)")
        for width, height in [(915,412), (740,360)]:
            self.page.set_viewport_size({"width":width,"height":height})
            for selector in ["#game-over-box","#game-over-text-2","#session-statistics-container",
                             "#game-over-close","#game-over-buttons .save-replay","#game-over-buttons .share-replay",
                             "#game-over-buttons .retry-game","#game-over-buttons .main-menu"]:
                self.bounds(self.page.locator(selector))
            self.bounds(self.page.locator("#right-side-bar-handle"))
            self.page.locator("#right-side-bar-handle").tap()
            settings=self.page.locator("#mobile-settings-dialog")
            expect(settings).to_be_visible()
            settings.get_by_role("button",name="닫기 ×").tap()
            expect(settings).to_be_hidden()
            expect(self.page.locator("#game-over-message")).to_be_visible()
            stats = self.page.locator("#session-statistics-container")
            self.assertTrue(stats.evaluate("(el) => { el.scrollTop=el.scrollHeight; return el.scrollTop>0; }"))
            self.assertGreater(stats.bounding_box()["height"], 80)
            self.screenshot(f"result-{width}")
        expect(self.page.locator("#mobile-forecast")).to_be_hidden()
        self.page.locator("#game-over-close").tap()
        expect(self.page.locator("#game-over-message")).to_be_hidden()
        expect(self.page.locator("#mobile-forecast")).to_be_hidden()
        expect(self.page.locator("#right-side-bar-handle")).to_be_visible()
        self.page.locator("#game-over-close").tap()
        expect(self.page.locator("#game-over-message")).to_be_visible()
        # The result is synthetic: the backend must refuse restart of a live game.
        response = self.page.evaluate("""async () => {
            const url = performance.getEntriesByType('resource').find(e => new URL(e.name).pathname === '/public/js/marvel/ui.js').name;
            const {UI}=await import(url);
            const response=await fetch('/retry_finished_game',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({game_id:UI.last_game_id})});
            return response.status;
        }""")
        self.assertEqual(response,409)
        self.page.locator("#game-over-buttons .main-menu").tap()
        expect(self.page.get_by_role("button",name="새 게임",exact=True)).to_be_visible()
        self.assertTrue(self.page.url.split('?')[0].endswith('/main'))
        self.assertEqual(self.errors, [])

    def test_mobile_flat_table_ignores_legacy_3d(self):
        # Simulate a previously enabled setting and old resume URL.
        self.page.add_init_script("""(() => {
            if (location.pathname === '/scene' || location.pathname === '/scene.html') {
                localStorage.setItem('form_cache_data', JSON.stringify({scene_3d:true}));
            }
            if (location.pathname === '/' || location.pathname === '/marvel' || location.pathname === '/marvel.html') {
                const url = new URL(location.href);
                url.searchParams.set('3d_scene','');
                history.replaceState(history.state,'',url);
            }
        })();""")
        self.start_game()
        self.wait_hand_images()
        settings=self.page.locator("#mobile-settings-dialog")
        self.page.locator("#right-side-bar-handle").tap()
        expect(settings.locator("#mobile-scene-3d-toggle")).to_have_count(0)
        settings.get_by_role("button",name="닫기 ×").tap()
        self.assertFalse(self.page.locator("body").evaluate("el=>el.classList.contains('mobile-scene-3d')"))
        result=self.page.evaluate("""async () => {
            const url=performance.getEntriesByType('resource').find(e=>new URL(e.name).pathname==='/public/js/marvel/scene.js').name;
            const {convertScenePosToWindowPos:forward,getMousePositionInScene:inverse}=await import(url);
            const scene=document.getElementById('scene');
            const w=scene.offsetWidth,h=scene.offsetHeight;
            const results=[];
            for(const [x,y] of [[w*.2,h*.2],[w*.5,h*.5],[w*.8,h*.8]]) {
                const mark=document.createElement('div');
                mark.style.cssText='position:absolute;pointer-events:none;width:0;height:0;left:'+x+'px;top:'+y+'px';
                scene.append(mark);
                const real=mark.getBoundingClientRect(),p=forward(x,y),q=inverse(p.x,p.y);
                results.push({screen:Math.hypot(real.left-p.x,real.top-p.y),roundtrip:Math.hypot(q.x-x,q.y-y)});
                mark.remove();
            }
            const hand=[...document.querySelectorAll('#player-all-hand-cards .card:not(.hide)')];
            const hit=hand.some(c=>{
                const r=c.getBoundingClientRect();
                return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)?.closest('.card')===c;
            });
            return {results,hit,transform:getComputedStyle(scene).transform,
                desktop:document.body.classList.contains('scene-3d')};
        }""")
        for p in result["results"]:
            self.assertLess(p["screen"],2)
            self.assertLess(p["roundtrip"],.01)
        self.assertTrue(result["hit"])
        self.assertEqual(result["transform"],"none")
        self.assertFalse(result["desktop"])
        self.bounds(self.page.locator("#right-side-bar-handle"))
        self.assertEqual(self.page.locator("#scene").evaluate("el=>getComputedStyle(el).transform"),"none")
        self.assertFalse(self.page.locator("body").evaluate("el=>el.classList.contains('mobile-scene-3d')"))
        self.assertEqual(self.errors, [])

    def test_gameplay_settings_and_mulligan(self):
        self.start_game()
        self.wait_hand_images()
        hand = self.page.locator("#player-all-hand-cards .card:not(.hide)")
        # Compare the actual preview footer controls with the board settings control.
        self.page.evaluate("""() => {
            const d=document.getElementById('touch-preview');
            const setting=document.getElementById('right-side-bar-handle').getBoundingClientRect();
            d.showModal();
            try {
                for(const el of [d, ...d.querySelectorAll('.touch-card-title,.touch-card-text,.touch-buttons button')]) {
                    if(getComputedStyle(el).userSelect !== 'none')
                        throw new Error('Preview permits native text selection');
                }
                const close=d.querySelector('.touch-buttons button:last-child');
                for(const type of ['contextmenu','selectstart']) {
                    if(close.dispatchEvent(new Event(type,{bubbles:true,cancelable:true})))
                        throw new Error('Preview did not cancel '+type);
                }
                for(const b of d.querySelectorAll('.touch-buttons > button:not([hidden])')) {
                    const r=b.getBoundingClientRect();
                    if(Math.abs(r.width-setting.width)>1 || Math.abs(r.height-setting.height)>1)
                        throw new Error('Preview footer and settings button dimensions differ');
                }
            } finally {d.close();}
        }""")
        for card in hand.all():
            self.bounds(card)
        self.assertTrue(self.page.evaluate("""() => [...document.querySelectorAll('#player-all-hand-cards .card:not(.hide)')].every(c => c.style.getPropertyValue('--hand-angle') !== '')"""))
        self.assertEqual(self.page.evaluate("""() => [
            parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--card-width')),
            parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--card-height'))
        ]"""), [155, 214])
        self.bounds(self.page.locator("#mobile-forecast"))
        self.page.locator("#mobile-forecast").tap()
        expect(self.page.locator("#mobile-forecast-dialog")).to_be_visible()
        expect(self.page.locator("#mobile-forecast-detail")).to_contain_text("조우 카드 기본")
        self.page.locator("#mobile-forecast-dialog").get_by_role("button",name="닫기").tap()
        self.assertGreaterEqual(self.page.locator("#scene .mobile-unit-stats").count(),1)
        # Native desktop hover details must not obscure mobile identity artwork.
        identity = self.page.locator("#scene .card.type-hero.has-mobile-hud, #scene .card.type-alter-ego.has-mobile-hud").first
        expect(identity.locator(":scope > .mobile-board-hud")).to_be_visible()
        self.assertTrue(identity.evaluate("""el => {
            const details=[...el.querySelectorAll('.info .hover-only')];
            return details.length > 0 && details.every(d => getComputedStyle(d).display === 'none');
        }"""))
        villain=self.page.locator("#area-villain .card.has-mobile-hud:not(.hide)").first
        hud=villain.locator(":scope > .mobile-board-hud")
        expect(hud).to_be_visible()
        self.assertGreaterEqual(hud.bounding_box()["x"],villain.bounding_box()["x"]+villain.bounding_box()["width"]-1)
        scheme=self.page.locator("#area-schemes-main .card.has-mobile-threat:not(.hide)").first
        expect(scheme.locator(":scope > .mobile-threat-hud")).to_be_visible()
        expect(scheme.locator(".mobile-threat-track")).to_be_visible()
        self.assertTrue(scheme.evaluate("(el) => el.querySelector('.mobile-threat-hud').getBoundingClientRect().top >= el.querySelector('.face').getBoundingClientRect().bottom-1"))
        self.assertTrue(hand.first.evaluate("(el) => {const m=new DOMMatrix(getComputedStyle(el).transform);return Math.hypot(m.a,m.b)>1.2;}"))
        self.screenshot("hand")
        # The desktop top piles deliberately use negative board coordinates.
        # Mobile must put real top cards entirely inside the camera clip.
        self.page.wait_for_function("""() => {
            const camera = document.getElementById('camera').getBoundingClientRect();
            const piles = ['encounter-deck-0','nemesis-pool','area-advanced'];
            return piles.every(id => {
                const cards = [...document.getElementById(id).querySelectorAll('.card:not(.hide)')];
                const top = cards.at(-1);
                if (!top) return false;
                const r = top.getBoundingClientRect();
                return r.width > 0 && r.height > 0 &&
                    r.top >= camera.top - 1 && r.bottom <= camera.bottom + 1 &&
                    r.left >= camera.left - 1 && r.right <= camera.right + 1;
            });
        }""")
        self.page.evaluate("""() => {
            const scene = document.getElementById('scene');
            const piles = [...scene.querySelectorAll('.encounter-deck,.encounter-discard-pile,#nemesis-pool,#area-advanced,#victory-display,#area-removed')];
            for (const pile of piles) {
                const s = getComputedStyle(pile);
                const y = Number(s.getPropertyValue('--y'));
                const x = Number(s.getPropertyValue('--x'));
                const h = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--card-height'));
                const w = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--card-width'));
                if (!Number.isFinite(x) || !Number.isFinite(y) || x < 0 || y < 0 ||
                    x + w > scene.offsetWidth || y + h > scene.offsetHeight) {
                    throw new Error('Clipped pile: ' + pile.id);
                }
            }
            const top = id => Number(getComputedStyle(document.getElementById(id)).getPropertyValue('--y'));
            const h = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--card-height'));
            if (top('encounter-deck-0') + h > top('encounter-discard-pile-0') ||
                top('nemesis-pool') + h > top('area-schemes-main') - 25) {
                throw new Error('Overlapping mobile pile rows');
            }
        }""")
        expect(self.page.locator("#mobile-pile-bar")).to_be_visible()
        self.assertTrue(self.page.locator("#nemesis-pool").evaluate("el=>getComputedStyle(el).visibility==='hidden'"))
        self.page.evaluate("""() => {
            const c=document.querySelector('#nemesis-pool .card:not(.hide)');
            c.classList.add('highlight-targets');
        }""")
        expect(self.page.locator("#mobile-pile-bar")).to_be_hidden()
        self.assertTrue(self.page.locator("#nemesis-pool").evaluate("el=>getComputedStyle(el).visibility==='visible'"))
        self.page.evaluate("document.querySelector('#nemesis-pool .card.highlight-targets').classList.remove('highlight-targets')")
        expect(self.page.locator("#mobile-pile-bar")).to_be_visible()
        self.screenshot("top-piles")
        # Pile dialogs use compact viewport typography rather than scene-scaled headings.
        for pool, button, title in [('nemesis-pool','nemesis','숙적 카드'),('area-advanced','advanced','다음 빌런·음모 단계')]:
            expect(self.page.locator('#mobile-pile-'+button)).to_be_visible()
            self.page.locator('#mobile-pile-'+button).tap()
            pile = self.page.locator('#touch-pile')
            expect(pile).to_be_visible()
            heading = pile.get_by_role('heading', name=title)
            expect(heading).to_be_visible()
            self.assertEqual(heading.evaluate("(el) => getComputedStyle(el).fontSize"), '18px')
            close = pile.get_by_role('button', name='닫기 ×')
            self.bounds(close)
            self.assertGreater(pile.locator('.touch-pile-list img').count(),0)
            self.screenshot(pool)
            close.tap()
            expect(pile).to_be_hidden()
        self.page.locator("#right-side-bar-handle").tap()
        dialog = self.page.locator("#mobile-settings-dialog")
        expect(dialog).to_be_visible()
        speed = dialog.locator("#anime-time")
        expect(speed).to_be_visible()
        self.bounds(speed)
        expect(dialog.locator("#all-hand-cards")).to_contain_text("손패:")
        expect(dialog.locator("#hide-no-action-cards")).to_contain_text("카드 표시:")
        expect(dialog.locator("#undo-btn")).to_be_visible()
        expect(self.page.locator("#players-pin")).to_be_hidden()
        self.screenshot("settings")
        # Settings must not replay the game or drop hand objects on Back.
        board_state = """() => ({
            step: window.Game.current_step_id,
            render: window.Game.world_descriptor.render_id,
            camera: document.getElementById('camera').style.transform,
            cards: [...document.querySelectorAll('#player-all-hand-cards .card:not(.hide),#player-all-area-hero .card:not(.hide),#area-villain .card:not(.hide)')].map(c => ({
                id: c.dataset.id,
                selected: c.classList.contains('selected'),
                x: c.style.getPropertyValue('--x'),
                y: c.style.getPropertyValue('--y')
            }))
        })"""
        original = self.page.evaluate(board_state)
        for index in range(3):
            if index > 0:
                self.page.locator("#right-side-bar-handle").tap()
                expect(dialog).to_be_visible()
            dialog.locator("#hide-no-action-cards").tap()
            dialog.locator("#all-hand-cards").tap()
            speed.fill("1.25" if index % 2 == 0 else "1")
            self.assertTrue(self.page.evaluate("window.MarvelTouch.back()"))
            expect(dialog).to_be_hidden()
            self.wait_hand_images()
            self.assertEqual(original, self.page.evaluate(board_state))
        self.screenshot("settings-back-stable")
        # History is independent from settings, dismissible without advancing
        # the game, and preserves the original controls in a collapsed panel.
        self.page.locator("#right-side-bar-handle").tap()
        expect(dialog).to_be_visible()
        dialog.get_by_role("button", name="기록", exact=True).tap()
        history = self.page.locator("#mobile-history-dialog")
        expect(history).to_be_visible()
        expect(dialog).to_be_hidden()
        self.bounds(history)
        expect(history.locator("#history-text .log-id").first).to_be_attached()
        self.assertFalse(history.locator("details").evaluate("(el) => el.open"))
        expect(history.locator("#ex-buttons")).to_be_hidden()
        self.screenshot("history-modal")
        history.locator("#mobile-history-close").tap()
        expect(history).to_be_hidden()
        self.assertEqual(original, self.page.evaluate(board_state))
        self.page.locator("#right-side-bar-handle").tap()
        dialog.get_by_role("button", name="기록", exact=True).tap()
        expect(history).to_be_visible()
        history.locator("summary").tap()
        expect(history.locator("#ex-buttons")).to_be_visible()
        self.assertTrue(self.page.evaluate("window.MarvelTouch.back()"))
        expect(history).to_be_hidden()
        self.assertEqual(original, self.page.evaluate(board_state))
        self.page.locator("#right-side-bar-handle").tap()
        expect(dialog).to_be_visible()
        # A tap outside the dialog must close it, not select the hand card
        # underneath or advance the server's game step.
        card = hand.first
        rect = card.bounding_box()
        self.assertIsNotNone(rect)
        x, y = rect["x"] + rect["width"] / 2, rect["y"] + rect["height"] / 2
        self.assertLess(x, dialog.bounding_box()["x"])
        state = "() => [window.Game.current_step_id, [...document.querySelectorAll('#player-all-hand-cards .card.selected')].map(x => x.dataset.id)]"
        before = self.page.evaluate(state)
        self.page.touchscreen.tap(x, y)
        expect(dialog).to_be_hidden()
        self.page.wait_for_timeout(600)
        self.assertEqual(before, self.page.evaluate(state))
        # A deliberate hand tap now selects a mulligan target.
        selectable = self.page.locator("#player-all-hand-cards .card.highlight-targets:not(.hide)").first
        expect(selectable).to_be_visible()
        selectable.tap()
        expect(selectable).to_have_class(re.compile(r"\bselected\b"))
        self.wait_hand_images()
        self.screenshot("mulligan-selected")
        # Wide initial landscape should use the available tabletop width.
        self.assertGreaterEqual(self.page.evaluate("""() =>
            Number(getComputedStyle(document.documentElement).getPropertyValue('--scene-width'))
        """), 1920)
        # Exercise the actual production layout with synthetic long prompt and
        # option content (no game action is submitted). Keep real card DOM.
        self.page.evaluate("""async () => {
            const {SelectStep} = await import('/public/js/marvel/select.js');
            SelectStep.restoreStep('effect');
            const p = document.getElementById('prompt-box-container');
            p.classList.remove('hide','display-none','prompt-anime');
            document.getElementById('prompt-text').textContent =
                'Nick Fury entered play. Choose an ability. ' + 'Select an enemy or resolve a response. '.repeat(5);
            const opts = document.getElementById('option-buttons');
            opts.replaceChildren();
            for (const label of ['Draw 3 cards','Deal 4 damage to an enemy',
                'Remove 2 threat from a scheme', 'A long ability description '.repeat(4)]) {
                const b = document.createElement('button');
                b.className = 'button'; b.textContent = label; opts.append(b);
            }
            opts.children[1].classList.add('clicked');
            document.getElementById('btn-ok').disabled = false;
            for (const step of ['target', 'cost', 'effect', 'card']) {
                SelectStep.restoreStep(step);
                const hidden=getComputedStyle(opts).display==='none';
                if(hidden !== ['target','cost'].includes(step) || opts.children.length!==4 ||
                    getComputedStyle(document.getElementById('btn-ok')).display==='none')
                    throw new Error('Mobile action visibility mismatch: '+step);
            }
            SelectStep.restoreStep('effect');
        }""")
        for width, height in [(915, 412), (740, 360)]:
            self.page.set_viewport_size({"width": width, "height": height})
            self.page.wait_for_function("""() => {
                const b = document.getElementById('camera').getBoundingClientRect();
                const r = document.getElementById('mobile-action-rail').getBoundingClientRect();
                const h = document.getElementById('mobile-progress-bar').getBoundingClientRect();
                return b.width > 0 && b.right <= innerWidth + 1 && b.right > r.left &&
                    b.top >= h.bottom - 1 && b.bottom <= innerHeight + 1 &&
                    r.width <= 131 && h.height <= 44;
            }""")
            prompt = self.page.locator("#prompt-box-container")
            options = self.page.locator("#option-buttons")
            ok = self.page.locator("#btn-ok")
            for element in [prompt, options, ok]:
                self.bounds(element)
            self.page.evaluate("""() => {
                const p = document.getElementById('prompt-box-container');
                const t = document.getElementById('prompt-text');
                const pr = p.getBoundingClientRect(), tr = t.getBoundingClientRect();
                if (tr.top < pr.top || tr.bottom > pr.bottom + 1 || t.scrollHeight <= t.clientHeight)
                    throw new Error('Long mobile prompt must start at the top and scroll');
                t.scrollTop = t.scrollHeight;
                if (t.scrollTop <= 0) throw new Error('Prompt cannot scroll');
                t.scrollTop = 0;
                // The same production prompt must center short raw messages,
                // including inline card links, without clipping long messages.
                const original = t.innerHTML;
                try {
                    t.innerHTML = '<span class="log-card">Rhino</span> 공격 예정';
                    const short = t.getBoundingClientRect();
                    const center = r => (r.top+r.bottom)/2;
                    if (t.scrollHeight > t.clientHeight + 1 || Math.abs(center(short)-center(pr)) > 1)
                        throw new Error('One-line raw prompt is not vertically centered');
                    t.innerHTML = '첫 번째 안내<br>두 번째 안내';
                    const two = t.getBoundingClientRect();
                    if (t.scrollHeight <= t.clientHeight + 1 && Math.abs(center(two)-center(pr)) > 1)
                        throw new Error('Two-line prompt that fits is not vertically centered');
                } finally {
                    t.innerHTML = original;
                    t.scrollTop = 0;
                }
            }""")
            p, o, c = prompt.bounding_box(), options.bounding_box(), ok.bounding_box()
            self.assertLessEqual(p["y"] + p["height"], o["y"] + 1)
            self.assertLessEqual(o["y"] + o["height"], c["y"] + 1)
            self.bounds(self.page.locator("#right-side-bar-handle"))
            self.assertEqual(self.page.locator("#mobile-action-rail #prompt-box-container").count(), 0)
            self.assertEqual(self.page.locator("#mobile-progress-bar #prompt-box-container").count(), 1)
            self.assertGreaterEqual(self.page.evaluate("""() => {
                const pos = id => Number(getComputedStyle(document.getElementById(id)).getPropertyValue('--x'));
                return pos('area-advanced') - pos('nemesis-pool');
            }"""), 190)
            self.screenshot(f"compact-action-layout-{width}")
        self.assertEqual(self.errors, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
