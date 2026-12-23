(() => {
  if (!/Android|iPhone|iPad/i.test(navigator.userAgent) && !matchMedia('(pointer:coarse)').matches) return;
  const q=(s,r=document)=>r.querySelector(s), el=(tag,cls,text)=>{const x=document.createElement(tag);if(cls)x.className=cls;if(text)x.textContent=text;return x;};
  const button=(text,fn,cls)=>{const x=el('button',cls,text);x.type='button';x.onclick=fn;return x;};
  const fields=[q('#set-images')?.closest('fieldset'),q('#split-scenario-selector'),q('#encounter-sets')?.closest('fieldset')?.parentElement,q('#modular-sets')?.closest('fieldset')?.parentElement,q('#heroes-1')?.closest('fieldset'),q('#game-start')];
  if(fields.some(f=>f?.tagName!=='FIELDSET'))return;
  const [sc,split,standard,modular,hero,game]=fields;
  const params=new URLSearchParams(location.search);
  const campaignId=params.get('campaign');
  const definition=Object.hasOwn(window.mobileCampaigns,campaignId)?window.mobileCampaigns[campaignId]:null;
  const campaignEntry=!!definition;
  const campaignPack=definition?.pack;
  const campaignStages=Object.keys(definition?.stages||{});
  const requestedStage=campaignStages.includes(params.get('scenario'))?params.get('scenario'):campaignStages[0];
  const flexible=campaignId==='fear_no_evil';
  function activeStage(){
    const active=q('#set-content button.click[data-scenario]');
    if(flexible&&active?.dataset.choiceType==='underling')return q('#split-scenarios button.click[data-scenario]')?.value;
    return active?.value.replace(/_expert$/,'');
  }
  let campaignInitialized=false;
  const rewardEntry=campaignEntry&&params.get('reward')==='1';
  let rewardReviewed=!rewardEntry, rewardOpening=false;
  let handoff=null;
  if(rewardEntry){
    try{const item=JSON.parse(sessionStorage.getItem('mobile-campaign-handoff')||'null');if(item?.campaign_id===campaignId&&item.next_stage===requestedStage&&Array.isArray(item.heroes))handoff=item;}catch{}
  }
  const shell=el('main','ml-shell'),header=el('header','ml-header'),title=el('h1'),steps=el('span','ml-steps'),body=el('div','ml-body'),foot=el('footer','ml-footer'),msg=el('span','ml-muted');
  let stage=0,slot=1,selected=null,loaded=false,kind='starter',catalogReady=!!window.setupCatalogReady;
  const back=button('‹ 이전',()=>{if(preview.open){preview.close();return;}if(stage)go(stage-1);else if(history.length>1)history.back();else location.assign('/');});
  const next=button('',()=>{if(stage<2)go(stage+1);else doCreateNewGame(Object.values(heroes).filter(Boolean).length>1?'hot_seat':'');},'ml-primary');
  if (!navigator.userAgent.includes('MarvelAndroid')) header.append(back);
  header.append(title,steps);foot.append(msg,next);shell.append(header,body,foot);document.body.prepend(shell);document.body.classList.add('ml-mobile');
  const panels=[0,1,2].map(()=>el('section','ml-panel'));body.append(...panels);
  const left=el('div','ml-scroll'),right=el('aside','ml-scroll ml-detail'),search=el('input','ml-search');search.type='search';search.placeholder='빌런 / 확장팩 검색';
  const scenarioName=el('h2','ml-scenario-name','시나리오를 선택하세요'),scenarioImage=el('img','ml-big'),mode=el('p','ml-scenario-mode'),scenarioPack=el('p','ml-muted ml-scenario-pack'),scenarioHeading=el('div','ml-scenario-heading');scenarioImage.alt='';scenarioHeading.append(el('span','ml-muted','선택한 시나리오'),scenarioName,mode,scenarioPack);scenarioHeading.setAttribute('aria-live','polite');
  const encounter=el('details','ml-settings');encounter.open=false;encounter.append(el('summary','','조우 세트 설정'),el('p','ml-muted','카드 터치: 선택 · 길게 누르기 또는 확대 아이콘: 미리보기'),standard,modular);
  // Keep the legacy file input available to desktop code, but remove it from the mobile wizard.
  const originalFile=q('#scenario-1')?.parentElement;if(originalFile){right.append(originalFile);originalFile.classList.add('ml-file');}
  const catalogStatus=el('p','ml-muted','확장팩을 불러오는 중…');left.append(search,catalogStatus,sc);const detailScroll=el('div','ml-detail-scroll');
  right.classList.add('ml-scenario-detail');
  right.prepend(scenarioHeading);detailScroll.append(scenarioImage,split,encounter);right.append(detailScroll);panels[0].append(left,right);
  // A top-layer modal is not clipped by a scrolling panel or its stacking context.
  const preview=el('dialog','ml-card-preview'),previewImg=el('img'),previewTitle=el('span','ml-preview-title'),previewClose=button('닫기 ×',()=>preview.close(),'ml-preview-close');
  previewImg.alt='카드 미리보기';previewImg.onclick=()=>preview.close();
  preview.append(previewTitle,previewImg,previewClose);
  document.body.append(preview);
  preview.addEventListener('click',e=>{if(e.target===preview)preview.close();});
  // Catalog type tells us whether a portrait bitmap is a rotated scheme.
  // Natural image dimensions tell us whether an imported pack already rotated it.
  const landscapeIds=new Set();
  const schemeTypes=new Set(['MainScheme','EncounterSideScheme','PlayerSideScheme','Insert']);
  const cardKey=img=>{try{return decodeURIComponent(new URL(img.getAttribute('src'),location.href).pathname.split('/').pop()).replace(/\.(png|jpg|jpeg|webp)$/i,'');}catch{return '';}};
  function orientArt(img){
    if(!img.naturalWidth||!img.naturalHeight)return;
    const native=img.naturalWidth>img.naturalHeight, landscape=native||landscapeIds.has(cardKey(img));
    img.classList.toggle('ml-landscape-art',landscape);
    img.classList.toggle('ml-legacy-sideways',landscape&&!native);
    const holder=img.parentElement;
    if(holder?.classList.contains('ml-art-frame'))holder.classList.toggle('ml-landscape-frame',landscape);
  }
  function watchArt(img){
    if(!img)return;
    if(!img.dataset.mlArtWatched){img.dataset.mlArtWatched='1';img.addEventListener('load',()=>orientArt(img));}
    if(img.complete)orientArt(img);
  }
  function frameButtonArt(b){
    const img=b.querySelector('img');if(!img)return;
    if(!img.parentElement.classList.contains('ml-art-frame')){
      const frame=el('span','ml-art-frame');img.before(frame);frame.append(img);
    }
    watchArt(img);
  }
  fetchFresh('get_cards_json?').then(r=>r.ok?r.json():{}).then(groups=>{
    for(const group of Object.values(groups))if(Array.isArray(group))for(const c of group)
      if(schemeTypes.has(c.type))landscapeIds.add(c.card_id);
    // Follow reprints referring to the printed type of an earlier card.
    for(const group of Object.values(groups))if(Array.isArray(group))for(const c of group)
      if(landscapeIds.has(c.full_link))landscapeIds.add(c.card_id);
    document.querySelectorAll('img[data-ml-art-watched]').forEach(orientArt);
  }).catch(()=>{});
  watchArt(previewImg);watchArt(scenarioImage);
  function openPreview(img,label){
    if(!img?.getAttribute('src'))return;
    previewImg.classList.remove('ml-landscape-art','ml-legacy-sideways');previewImg.src=img.currentSrc||img.src;orientArt(previewImg);previewTitle.textContent=label||'카드 미리보기';
    if(!preview.open)preview.showModal();
  }
  scenarioImage.onclick=()=>openPreview(scenarioImage,scenarioName.textContent);
  const previewSelector='#encounter-sets button:has(img),#modular-sets button:has(img),#set-content button[data-scenario]:has(img),#split-scenarios button[data-scenario]:has(img)';
  function showButtonCard(b){openPreview(b.querySelector('img'),b.dataset.caption||b.dataset.display||b.dataset.name||b.title||'카드 미리보기');}
  function addPreviewIcons(){
    document.querySelectorAll(previewSelector).forEach(b=>{
      b.classList.remove('right-clicked');
      frameButtonArt(b);
      if(b.querySelector('.ml-preview-icon'))return;
      const icon=el('span','ml-preview-icon','⌕');icon.setAttribute('aria-label','카드 확대');icon.title='카드 확대';
      b.append(icon);
    });
  }
  let hold=null,suppressButton=null,suppressUntil=0;
  function cancelHold(){if(hold){clearTimeout(hold.timer);hold=null;}}
  function previewButton(b){cancelHold();suppressButton=b;suppressUntil=performance.now()+1000;showButtonCard(b);}
  document.addEventListener('pointerdown',e=>{
    cancelHold();
    if(e.pointerType!=='touch'||e.target.closest('.ml-preview-icon'))return;
    const b=e.target.closest(previewSelector);if(!b)return;
    hold={b,id:e.pointerId,x:e.clientX,y:e.clientY,timer:setTimeout(()=>previewButton(b),500)};
  },true);
  document.addEventListener('pointermove',e=>{if(hold&&hold.id===e.pointerId&&Math.hypot(e.clientX-hold.x,e.clientY-hold.y)>12)cancelHold();},true);
  document.addEventListener('pointerup',cancelHold,true);
  document.addEventListener('pointercancel',cancelHold,true);
  document.addEventListener('contextmenu',e=>{
    const b=e.target.closest(previewSelector);if(!b)return;
    e.preventDefault();e.stopImmediatePropagation();previewButton(b);
  },true);
  document.addEventListener('click',e=>{
    const b=e.target.closest(previewSelector);if(!b)return;
    if(e.target.closest('.ml-preview-icon')){e.preventDefault();e.stopImmediatePropagation();previewButton(b);}
    else if(suppressButton===b&&performance.now()<suppressUntil){e.preventDefault();e.stopImmediatePropagation();suppressButton=null;}
  },true);

  function image(img,id){if(id){img.hidden=false;const name=get_name(id);if(img.getAttribute('src')!==name){img.classList.remove('ml-landscape-art','ml-legacy-sideways');img.src=name;}watchArt(img);}else{img.hidden=true;img.removeAttribute('src');}}
  function filter(){const term=search.value.trim().toLowerCase();document.querySelectorAll('#set-images>.set').forEach(p=>{p.classList.toggle('ml-filter',(campaignEntry&&p.dataset.package!==campaignPack)||!!term&&!((p.dataset.package||'').toLowerCase().includes(term)||[...p.querySelectorAll('button[data-scenario]')].some(b=>(b.title+' '+b.value).toLowerCase().includes(term))));});document.querySelectorAll('#set-content button[data-scenario]').forEach(b=>{b.classList.toggle('ml-filter',!!term&&!(q('#set-images>.set.click')?.dataset.package||'').toLowerCase().includes(term)&&!(b.title+' '+b.value).toLowerCase().includes(term));});}
  function annotate(){document.querySelectorAll('#set-content button[data-scenario],#split-scenarios button[data-scenario]').forEach(b=>{try{const d=JSON.parse(b.dataset.scenario);b.dataset.caption=d.name||b.value;b.dataset.mode=d.expert?'전문가':'일반';b.setAttribute('aria-label',b.dataset.caption+' '+b.dataset.mode);}catch{}});addPreviewIcons();filter();}
  search.oninput=filter;
  const hleft=el('div','ml-scroll'),hright=el('aside','ml-scroll ml-detail'),hsearch=el('input','ml-search');hsearch.type='search';hsearch.placeholder='히어로 / 덱 검색';
  const tabs=el('div','ml-tabs'),grid=el('div','ml-grid'),status=el('p','ml-muted','덱 목록을 준비합니다.'),himage=el('img','ml-big'),hname=el('h2','','히어로 선택'),hinfo=el('p','ml-muted'),slots=el('div','ml-slots');himage.alt='';
  const add=button('플레이어 1에 추가',()=>{if(selected){SetHero(selected,slot);refresh();}},'ml-primary');add.disabled=true;
  const starter=button('초심자용 덱',()=>{kind='starter';render();}),custom=button('내 덱',()=>{kind='custom';render();});tabs.append(starter,custom);
  hleft.append(hsearch,tabs,status,grid);hright.append(himage,hname,hinfo,add,slots,hero);panels[1].append(hleft,hright);
  const hp=hero.querySelector('p');if(hp){hp.replaceChildren(document.createTextNode('사용자 덱: '),button('JSON 붙여넣기',()=>{const t=prompt('덱 JSON을 붙여넣으세요.');if(t)try{SetHero(JSON.parse(t),slot);refresh();}catch{alert('올바른 덱 JSON을 입력하세요.');}}));}
  const summary=el('div','ml-scroll'),finalCards=el('div','ml-versus'),finalInfo=el('p','ml-muted'),advanced=el('div','ml-scroll ml-detail');
  summary.append(el('h2','','출격 준비'),finalCards,finalInfo);
  // The original controls are the only persisted / submitted values.
  // Move them, never replace the IDs or their engine-facing handlers.
  const heroic=q('#mode_heroic_slider'),skirmish=q('#mode_skirmish');
  const controls=el('div','ml-quick-controls'),difficultyRow=el('div','ml-difficulty-row');
  const difficultyHelp=el('p','ml-option-help');
  let difficultyBusy=false;
  function difficultyTarget(expert){
    const current=q('#set-content button.click[data-scenario]');
    if(!current||current.dataset.choiceType!=='combined'||!scenario)return null;
    const wanted=current.value.replace(/_expert$/,'')+(expert?'_expert':'');
    return [...document.querySelectorAll('#set-content button[data-scenario]')].find(b=>b.value===wanted&&!b.disabled&&b.dataset.choiceType==='combined')||null;
  }
  async function changeDifficulty(expert){
    if(difficultyBusy||!scenario||!!scenario.expert===expert)return;
    const target=difficultyTarget(expert);if(!target)return;
    difficultyBusy=true;refreshQuick();next.disabled=true;
    try{
      const data=await getScenario(target.value);
      if(!data||!!data.expert!==expert)throw Error('난이도 데이터 불일치');
      // Use the complete preset: expert mode has its own villain stages and
      // required encounter sets, not just an expert boolean.
      SetScenario(data);
      document.querySelectorAll('#set-content button.click').forEach(b=>b.classList.remove('click'));
      target.classList.add('click');
    }catch(e){difficultyHelp.textContent='난이도를 변경하지 못했습니다.';console.warn(e);}
    finally{difficultyBusy=false;refresh();}
  }
  const normal=button('일반',()=>changeDifficulty(false)),expert=button('전문가',()=>changeDifficulty(true));
  normal.id='ml-difficulty-normal';expert.id='ml-difficulty-expert';
  difficultyRow.append(normal,expert);
  const difficultyGroup=el('div','ml-quick-group');difficultyGroup.append(el('strong','','난이도'),difficultyRow,difficultyHelp);
  const stepper=el('div','ml-stepper'),heroicValue=el('output','ml-heroic-value');
  heroicValue.id='ml-heroic-value';
  function changeHeroic(delta){
    heroic.value=String(Math.max(0,Math.min(8,Number(heroic.value)+delta)));
    heroic.dispatchEvent(new Event('input',{bubbles:true}));
    heroic.dispatchEvent(new Event('change',{bubbles:true}));
    refreshQuick();
  }
  const minus=button('−',()=>changeHeroic(-1)),plus=button('+',()=>changeHeroic(1));
  minus.id='ml-heroic-minus';plus.id='ml-heroic-plus';
  minus.setAttribute('aria-label','영웅 모드 단계 낮추기');plus.setAttribute('aria-label','영웅 모드 단계 높이기');
  stepper.append(minus,heroicValue,plus);
  const heroicRow=el('div','ml-quick-row');heroicRow.append(el('strong','','영웅 모드'),stepper);
  const heroicHelp=el('p','ml-option-help');heroicHelp.id='ml-heroic-help';
  const heroicGroup=el('div','ml-quick-group');heroicGroup.append(heroicRow,heroicHelp);
  const shortButton=button('끔',()=>{skirmish.checked=!skirmish.checked;skirmish.dispatchEvent(new Event('change',{bubbles:true}));refreshQuick();});
  shortButton.id='ml-skirmish-toggle';shortButton.setAttribute('aria-label','전초전 모드');
  const shortRow=el('div','ml-quick-row');shortRow.append(el('strong','','전초전 모드'),shortButton);
  const shortGroup=el('div','ml-quick-group');shortGroup.append(shortRow,el('p','ml-option-help','빌런 한 단계만 상대하는 짧은 게임'));
  controls.append(difficultyGroup,heroicGroup,shortGroup);
  advanced.classList.add('ml-quick-panel');
  advanced.append(el('h2','','게임 설정'),controls);
  panels[2].append(summary,advanced);
  panels[2].classList.add('ml-final-panel');

  const settingsDialog=el('dialog','ml-advanced-dialog');
  settingsDialog.id='ml-advanced-dialog';settingsDialog.setAttribute('aria-label','고급 설정');
  const settingsHeader=el('header','ml-advanced-header');
  const closeAdvanced=button('닫기 ×',()=>settingsDialog.close());
  settingsHeader.append(el('h2','','고급 설정'),closeAdvanced);
  const settingsNav=el('nav','ml-advanced-nav'),settingsContent=el('div','ml-advanced-content');
  const settingsBody=el('div','ml-advanced-body');settingsBody.append(settingsNav,settingsContent);
  settingsDialog.append(settingsHeader,settingsBody);
  document.body.append(settingsDialog);
  const categories=['게임','규칙','화면·알림','개발'];
  const pages=categories.map(name=>{const page=el('section','ml-advanced-page');page.dataset.category=name;settingsContent.append(page);return page;});
  const tabButtons=categories.map((name,i)=>{
    const b=button(name,()=>selectSettingsTab(i));b.dataset.category=name;settingsNav.append(b);return b;
  });
  function selectSettingsTab(i){
    pages.forEach((page,n)=>page.hidden=n!==i);
    tabButtons.forEach((b,n)=>{b.classList.toggle('ml-active',n===i);b.setAttribute('aria-pressed',String(n===i));});
    settingsContent.scrollTop=0;
  }
  function moveOption(page,node,title,description){
    if(!node)return;
    const wrap=el('div','ml-advanced-option');
    if(title)wrap.append(el('strong','',title));
    wrap.append(node);
    if(description)wrap.append(el('p','ml-option-help',description));
    page.append(wrap);
  }
  const seed=q('#seed_div'),seedRow=seed.parentElement;
  moveOption(pages[0],seedRow,'게임 시드','같은 시드와 동일한 선택으로 게임을 재현할 수 있습니다.');
  seedRow.classList.add('ml-seed-row');
  const seedLabel=seedRow.querySelector('p');if(seedLabel)seedLabel.hidden=true;
  moveOption(pages[0],q('#remove_standard_set_restriction').closest('label'),null,'일반·전문가 조우 세트의 조합 제한을 해제합니다.');
  const campaign=q('#mode_campaign_container');
  // Preserve the original availability class and the existing change handler.
  if(campaign){
    for(const n of campaign.childNodes)if(n.nodeType===Node.TEXT_NODE&&n.textContent.includes('Campaign'))n.textContent='캠페인 (실험적): ';
    pages[0].append(campaign);
  }
  moveOption(pages[0],q('#campaign_log'),null,null);
  const campaignLogButton=button('캠페인 기록지',()=>{
    selectSettingsTab(0);settingsDialog.showModal();
    const log=q('#campaign_log');if(log){log.open=true;log.scrollIntoView({block:'start'});}
  });
  campaignLogButton.id='ml-campaign-log';campaignLogButton.hidden=!campaignEntry;
  if(rewardEntry){
    campaignLogButton.textContent='승리 보상 · 기록지 확인';
    const save=q('#save_campaign_log_button');
    save.addEventListener('click',async()=>{
      // The legacy save handler owns persistence. Wait for its completion;
      // only a successful save unlocks the next game's start.
      while(save.disabled)await new Promise(r=>setTimeout(r,100));
      if(q('#campaign_log_save_status').textContent==='캠페인 기록지가 저장되었습니다.'){
        rewardReviewed=true;openChapterWhenReady();sessionStorage.removeItem('mobile-campaign-handoff');refresh();
      }
    });
  }
  if(campaignEntry){advanced.prepend(campaignLogButton);summary.prepend(el('p','ml-muted',definition.title+' · 보상 및 이월 상태는 캠페인 기록지에서 직접 관리합니다.'));}
  function syncCampaign(pack,active){
    if(!campaignEntry)return true;
    const selector=q('#campaign_selector');
    if(!selector||pack?.dataset.package!==campaignPack||!active||
       !campaignStages.includes(activeStage())||
       ![...selector.options].some(o=>o.value===campaignId))return false;
    if(selector.value!==campaignId){
      selector.value=campaignId;selector.dispatchEvent(new Event('change',{bubbles:true}));
    }
    selector.disabled=true;
    const labels={'Remaining hit points':'남은 체력','Obligations':'의무 카드','Tech Upgrade':'기술 업그레이드','tech upgrade removed from campaign':'기술 업그레이드 캠페인에서 제거','Basic Upgrade':'기본 업그레이드','Basic Condition replaced with Improved side':'기본 카드를 향상된 면으로 교체','Rescued Allies':'구출한 동료','Experimental Weapons added to encounter deck':'조우 덱에 추가된 실험용 무기','Number of delay counters on main scheme':'주요 음모의 지연 카운터 수','Players engaged with minions':'하수인과 교전한 플레이어','Allies removed from the campaign':'캠페인에서 제거한 동료'};
    for(const row of document.querySelectorAll('#campaign_log_container tr')){
      const field=row.querySelector('[data-key]'),cell=row.cells[0];
      if(!field||!cell)continue;
      const key=field.dataset.key,match=key.match(/^Player (\d+) (.+)$/);
      const label=match?labels[match[2]]:labels[key];
      if(label)cell.textContent=(match?'플레이어 '+match[1]+' · ':'')+label;
    }
    return true;
  }
  moveOption(pages[0],q('#challenge'),null,'시나리오에서 활성화된 도전 과제입니다.');
  const rules=q('#rules');
  const ruleLabels={
    v16_all:['참조 안내서 1.6 전체','아래 1.6 규칙을 일괄 적용합니다.'],
    v16_player_elimination:['플레이어 탈락 처리','탈락한 플레이어의 소유 카드를 버린 더미에 놓습니다.'],
    v16_reveal:['조우 카드 공개 순서','받은 순서대로 뒷면 조우 카드를 공개하고 해결합니다.'],
    v16_teamwork:['팀워크','새로 등장한 팀워크 하수인의 활성화를 처리합니다.'],
    v16_referential_ability:['동일 이름 카드 참조','카드 자체, 같은 세트, 기타 카드 순으로 참조합니다.'],
    v16_confuse_stun:['기절·혼란','유효한 목표가 없어도 해당 상태 해제를 위한 공격·저지를 시도할 수 있습니다.'],
    v18_timing:['참조 안내서 1.8 타이밍','동일 사건의 난입·반응 처리 순서를 적용합니다.'],
    encounter_cards_ignore_crisis:['위기 아이콘 예외','환경·조우 카드의 효과에 위기 아이콘 제한을 적용하지 않습니다.'],
    crisis_of_infinite_deadpools:["'Pool 전용 조우 카드","'Pool 성향을 사용하면 전용 조우 카드를 추가합니다."]
  };
  for(const [id,[name,desc]] of Object.entries(ruleLabels)){
    const label=q('#'+id)?.closest('label');if(!label)continue;
    const p=label.querySelector('p');if(p){p.textContent=name;p.removeAttribute('data-tooltip');}
    const tip=label.querySelector('.tooltip');if(tip)tip.hidden=true;
    label.append(el('small','ml-option-help',desc));
  }
  if(rules){rules.open=true;moveOption(pages[1],rules,null,'일반 플레이에서는 기본 규칙을 유지하는 것을 권장합니다.');}
  for(const [id,desc] of [['statistics_notification','플레이 중 통계 알림 표시 빈도'],['show_achievement','업적 달성 시 알림 표시'],['show_deck_during_full_search','덱 전체 검색 능력 사용 시 덱 표시']]){
    const input=q('#'+id);
    if(input)moveOption(pages[2],input.closest('label')||input.parentElement,null,desc);
  }
  // Remove the mobile-only unsupported option; desktop retains the original form.
  q('#scene_3d')?.closest('label')?.remove();
  moveOption(pages[3],q('#hide_bug_report')?.closest('label'),null,'오류 분석을 위해 메시지 표시를 유지하는 것을 권장합니다.');
  pages[3].append(el('p','ml-option-help','게임 중에는 설정 → 버그 신고용 로그 내보내기를 이용할 수 있습니다.'));
  moveOption(pages[3],q('#clearCacheButton'),null,'저장된 게임 준비 설정을 초기화합니다.');
  // Hide only the redundant old layout. Keep the original form alive for
  // loadFormState(), scenario setup, and doCreateNewGame().
  game.hidden=true;game.style.display='none';advanced.append(game);
  const advancedButton=button('고급 설정',()=>{selectSettingsTab(0);settingsDialog.showModal();});
  advancedButton.id='ml-open-advanced';advancedButton.hidden=true;foot.insertBefore(advancedButton,next);
  selectSettingsTab(0);
  function refreshQuick(){
    const s=scenario;
    normal.classList.toggle('ml-active',!!s&&!s.expert);
    expert.classList.toggle('ml-active',!!s&&!!s.expert);
    normal.setAttribute('aria-pressed',String(!!s&&!s.expert));expert.setAttribute('aria-pressed',String(!!s&&!!s.expert));
    normal.disabled=difficultyBusy||!s||(!difficultyTarget(false)&&!!s.expert);
    expert.disabled=difficultyBusy||!s||(!difficultyTarget(true)&&!s.expert);
    difficultyHelp.textContent=difficultyBusy?'난이도 변경 중…':(!difficultyTarget(!s?.expert)?'이 시나리오의 난이도는 시나리오 선택 화면에서 변경하세요.':'난이도 변경 시 기본 조우 세트도 다시 구성됩니다.');
    const n=Number(heroic.value)||0;heroicValue.textContent=n?'+'+n:'끔';
    minus.disabled=n<=0;plus.disabled=n>=8;
    heroicHelp.textContent=n?'플레이어마다 추가 조우 카드 '+n+'장':'추가 조우 카드 없음';
    heroicHelp.classList.toggle('ml-warning',n>0);
    shortButton.textContent=skirmish.checked?'켬':'끔';shortButton.classList.toggle('ml-active',skirmish.checked);
    shortButton.setAttribute('aria-pressed',String(skirmish.checked));
  }
  document.addEventListener('input',e=>{if(e.target===heroic)refreshQuick();});
  document.addEventListener('change',e=>{if(e.target===skirmish)refreshQuick();});
  document.addEventListener('DOMContentLoaded',()=>queueMicrotask(refreshQuick));

  const records={starter:[],custom:[]};
  function cardTile(name,id,sub){const box=el('div','ml-tile'),img=el('img');img.alt='';image(img,id);box.append(img,el('strong','',name),el('small','ml-muted',sub));return box;}
  function refresh(){
    const s=scenario||selected_underling;
    const active=q('#set-content button.click[data-scenario]');
    const pack=q('#set-images>.set.click');
    scenarioName.textContent=s?.name||active?.dataset.caption||active?.title||'시나리오를 선택하세요';
    const campaignReady=syncCampaign(pack,active);
    mode.textContent=s?(campaignEntry?'캠페인 · ':'')+(s.expert?'전문가 모드':'일반 모드')+(scenario?'':' · 주요 음모 선택 필요'):active?'선택 확인 중…':'확장팩과 빌런을 선택하세요.';
    mode.classList.toggle('ml-expert',!!s?.expert);
    scenarioPack.textContent=pack?.dataset.package||'';
    scenarioPack.hidden=!scenarioPack.textContent;
    image(scenarioImage,s?.villain?.[0]||s?.schemes?.[0]||s?.set_aside?.[0]);
    slots.replaceChildren();for(let i=1;i<=4;i++){const row=el('div','ml-slot'),b=button('P'+i+' · '+(heroes[i]?.name||'선택 안 함'),()=>{slot=i;refresh();},slot===i?'ml-active':'');row.append(b);if(heroes[i])row.append(button('×',()=>{SetHero({},i);refresh();}));slots.append(row);}
    add.textContent='플레이어 '+slot+'에 '+(heroes[slot]?'교체':'추가');
    finalCards.replaceChildren();
    const team=el('div','ml-versus-team'),enemy=el('div','ml-versus-team');
    const count=Object.values(heroes).filter(Boolean).length;
    Object.entries(heroes).filter(([,d])=>d).forEach(([i,d])=>team.append(cardTile(d.name,d.hero?.[0],'플레이어 '+i+' · '+((d.hero_deck?.length||0)+(d.player_deck?.length||0))+'장')));
    if(scenario)enemy.append(cardTile(scenario.name,scenario.villain?.[0]||scenario.schemes?.[0],scenario.expert?'전문가 모드':'일반 모드'));
    finalCards.append(team,el('strong','ml-vs','VS'),enemy);
    finalInfo.textContent='조우 세트 '+document.querySelectorAll('#encounter-sets button.click,#modular-sets button.click').length+'개 · 플레이어 '+count+'명';
    refreshQuick();advancedButton.hidden=stage!==2;
    const selectedPreset=active?.dataset.scenario?JSON.parse(active.dataset.scenario):null;
    const campaignValid=!campaignEntry||(campaignReady&&scenario&&(flexible&&selectedPreset?.kind==='underling'?selectedPreset.name+' / '+definition.stages[activeStage()]:selectedPreset?.name)===scenario.name&&!!selectedPreset.expert===!!scenario.expert);
    next.disabled=difficultyBusy||!campaignValid||(stage===2&&!rewardReviewed)||(stage===0?!catalogReady||!scenario:!count||!scenario);
    msg.textContent=stage===0?(scenario?(scenario.name||active?.title||'시나리오 선택 완료')+' · '+(scenario.expert?'전문가 모드':'일반 모드'):catalogReady?'빌런과 난이도를 선택하세요.':'시나리오 불러오는 중…'):stage===1?'히어로와 덱을 선택하세요.':'선택한 구성으로 게임을 시작합니다.';
  }
  function go(n){stage=n;panels.forEach((p,i)=>p.hidden=i!==n);title.textContent=(campaignEntry?'캠페인 · ':'')+['시나리오 선택','히어로 선택','게임 준비'][n];steps.textContent=(n+1)+' / 3';next.textContent=['히어로 선택 →','게임 준비 →','게임 시작'][n];if(n===1&&!loaded)load();refresh();}
  function render(){
    const term=hsearch.value.trim().toLowerCase(),list=records[kind].filter(r=>r.name.toLowerCase().includes(term));starter.classList.toggle('ml-active',kind==='starter');custom.classList.toggle('ml-active',kind==='custom');grid.replaceChildren();
    for(const r of list){const tile=button('',()=>{selected=r.data;hname.textContent=r.name;hinfo.textContent='플레이어 덱 '+selected.player_deck.length+'장';image(himage,selected.hero[0]);add.disabled=false;render();},'ml-tile'+(selected===r.data&&r.data?' ml-active':''));const img=el('img');img.alt='';img.loading='lazy';image(img,r.data?.hero?.[0]);tile.append(img,el('strong','',r.name));tile.disabled=!r.data;grid.append(tile);}
    status.textContent=list.length+'개 덱';
  }
  async function load(){loaded=true;await Promise.all([['starter','list_starter_deck?'],['custom','list_deck?']].map(async([k,url])=>{try{const res=await fetchFresh(url);if(!res.ok)throw Error();records[k]=[...new Set((await res.json()).map(getFileName))].map(key=>({key,name:key.replace(/_/g,' '),data:null}));if(kind===k)render();let i=0;await Promise.all(Array.from({length:4},async()=>{while(i<records[k].length){const r=records[k][i++];try{const a=await fetchFresh('get_hero_json?'+encodeURIComponent(r.key));if(!a.ok)throw Error();const d=await a.json();if(d.hero?.[0]&&Array.isArray(d.player_deck)){r.data=d;r.name=d.name||r.name;}}catch{}if(kind===k)render();}}));}catch{status.textContent='덱 목록을 불러오지 못했습니다.';}}));}
  hsearch.oninput=render;
  const oldScenario=SetScenario;SetScenario=function(...a){const r=oldScenario.apply(this,a);queueMicrotask(refresh);return r;};
  const oldHero=SetHero;SetHero=function(...a){const r=oldHero.apply(this,a);queueMicrotask(refresh);return r;};
  const observer=new MutationObserver(()=>{annotate();refresh();});observer.observe(q('#set-content'),{childList:true,subtree:true});observer.observe(q('#split-scenarios'),{childList:true,subtree:true});observer.observe(q('#encounter-sets'),{childList:true,subtree:true});observer.observe(q('#modular-sets'),{childList:true,subtree:true});
  [left,right].forEach(x=>x.addEventListener('click',()=>queueMicrotask(refresh)));
  function ready(){
    catalogReady=true;const sets=[...document.querySelectorAll('#set-images>.set:not(.disable)')];
    catalogStatus.textContent=sets.length?'확장팩을 선택한 다음 빌런 카드를 선택하세요.':'사용 가능한 시나리오가 없습니다.';
    if(campaignEntry){
      catalogStatus.textContent=definition.title+(flexible?' · 사건과 빌런을 선택하세요':' · 시나리오 '+campaignStages.length+'종');
      if(!campaignInitialized){
        campaignInitialized=true;
        const pack=sets.find(p=>p.dataset.package===campaignPack);
        if(pack){
          pack.click();
          const paired=flexible&&requestedStage!=='kingpin';
          const suffix=params.get('expert')==='1'?'_expert':'';
          const choices=[...document.querySelectorAll('#set-content button[data-scenario]:not(:disabled)')];
          const stageButton=paired?
            [...document.querySelectorAll('#split-scenarios button[data-scenario]')].find(b=>b.value===requestedStage):
            choices.find(b=>b.value===requestedStage+suffix);
          stageButton?.click();
          if(paired){
            // A case and its underling are selected independently.
            Promise.resolve(campaignSettingsReady).then(()=>{
              if(q('#set-content button.click')||!stageButton?.classList.contains('click'))return;
              const log=savedCampaignSettings[campaignId]||{};
              const used=Object.entries(log).filter(([k])=>k.endsWith(' Villain')).map(([,v])=>v);
              const pool=choices.filter(b=>b.dataset.choiceType==='underling'&&b.value.endsWith('_expert')===!!suffix);
              const target=pool.find(b=>b.title===log[definition.stages[requestedStage]+' Villain'])||
                pool.find(b=>!used.includes(b.title))||pool[0];
              target?.click();
            });
          }
          if(rewardEntry&&!rewardOpening){
            rewardOpening=true;
            (async()=>{
              // Catalog selection and persisted record loading are asynchronous.
              // Never open a blank log over the previous campaign's data.
              await (campaignSettingsReady||Promise.resolve());
              for(let i=0;i<300;i++){
                if(scenario&&q('#campaign_selector').value===campaignId&&activeStage()===requestedStage){
                  if(handoff?.heroes.length){handoff.heroes.slice(0,4).forEach((h,i)=>SetHero(h,i+1));go(paired?0:2);}
                  else go(1);
                  campaignLogButton.click();
                  return;
                }
                await new Promise(r=>setTimeout(r,100));
              }
            })().catch(console.warn);
          }}
        else catalogStatus.textContent='캠페인 시나리오를 불러올 수 없습니다.';
      }
    }else if(!q('#set-images>.set.click')&&sets.length&&!scenario)sets[0].click();
    annotate();refresh();
  }
  function failed(){catalogStatus.textContent='시나리오 목록을 불러오지 못했습니다.';catalogStatus.append(button('다시 시도',()=>location.reload()));}
  window.addEventListener('setup-catalog-ready',ready);
  window.addEventListener('setup-catalog-error',failed);
  if(catalogReady)ready();else if(window.setupCatalogError)failed();
  // Optional local comic library. The reader never writes to campaign state.
  let comicDialog, openChapterWhenReady=()=>{};
  if(campaignEntry && window.MCComicPack){
    const pack=window.MCComicPack;
    const books=pack.books;
    let url=null, request=0;
    function releaseImage(){
      request++;
      if(url)URL.revokeObjectURL(url);
      url=null;img.removeAttribute('src');img.hidden=true;
    }
    const reader=comicDialog=el('dialog');
    reader.id='ml-comics';
    reader.addEventListener('close',releaseImage);
    reader.setAttribute('aria-label','캠페인 만화');
    const styles=el('style');
    styles.textContent=`
      #ml-comics[open]{position:fixed;inset:0;margin:auto;width:100vw;height:100dvh;max-width:100vw;max-height:100dvh;box-sizing:border-box;padding:0;border:0;background:#081310;color:white;display:flex;flex-direction:column}
      #ml-comics nav{display:flex;align-items:center;gap:6px;padding:5px 10px;background:#153027}
      #ml-comics select,#ml-comics button,#ml-read{font:600 14px sans-serif;color:#fff;background:#244c40;padding:8px;border:1px solid #659b86;border-radius:8px;min-height:38px}
      #ml-comics select{min-width:0;flex:1}
      #ml-comics button:disabled{opacity:.42}
      #ml-comics .pages{min-height:0;flex:1;overflow:auto;overscroll-behavior:contain;touch-action:pan-x pan-y pinch-zoom}
      #ml-comics .pages img{display:block;margin:auto;width:100%;height:auto;max-width:none;max-height:none}
      #ml-comics .pages.fit img{height:100%;object-fit:contain}
      #ml-comics .pages img[hidden]{display:none}
      #ml-comics .pages p{text-align:center;color:white}
    `;
    const bar=el('nav'),book=el('select'),page=el('select'),area=el('div','pages'),img=el('img'),error=el('p','','이미지를 불러올 수 없습니다.');
    book.setAttribute('aria-label','캠페인');page.setAttribute('aria-label','페이지');
    const names={cover:'표지',nyc_map:'뉴욕 지도',scen_protection_racket:'래프트 탈옥',scen_raft_breakout:'미술관 강도',scen_art_museum_heist:'도주',scen_the_getaway:'인쇄 중단',scen_stop_the_presses:'킹핀'};
    const label=k=>book.value==='fear_no_evil'&&k==='ch1_intro_02'?'보호비 갈취':names[k]||k.replace(/^ch(\d+)_intro_0/,'$1장 · ').replace(/^ending_0/,'엔딩 · ').replace(/^cw_0/,'시빌 워 · ');
    for(const [key,[name]] of Object.entries(books))book.add(new Option(name,key));
    let chapterPages=null;
    const currentPages=()=>chapterPages||books[book.value][1];
    async function show(i){
      const pages=currentPages(),key=pages[i];
      if(!key)return;
      page.selectedIndex=i;prev.disabled=i===0;nextPage.disabled=i===pages.length-1;
      area.scrollTop=0;error.hidden=true;img.hidden=false;
      img.alt=label(key);
      releaseImage();
      const current=request;
      try{
        const blob=await pack.get(book.value,key);
        if(current!==request)return;
        if(!blob)throw Error();
        img.dataset.page=key;
        img.src=url=URL.createObjectURL(blob);
        img.hidden=false;
      }catch{if(current===request)error.hidden=false;}
    }
    function choose(first,chapterOnly=false){
      chapterPages=chapterOnly?(flexible?[first]:books[book.value][1].filter(k=>k.startsWith(first.slice(0,-2)))):null;
      book.disabled=chapterOnly;
      zoom.textContent='한 장 보기';area.classList.remove('fit');
      page.replaceChildren();
      const pages=currentPages();
      pages.forEach((k,i)=>page.add(new Option((i+1)+' / '+pages.length+'  '+label(k),k)));
      show(Math.max(0,pages.indexOf(first)));
    }
    const prev=button('이전',()=>show(page.selectedIndex-1));
    const nextPage=button('다음',()=>show(page.selectedIndex+1));
    const zoom=button('한 장 보기',()=>{zoom.textContent=area.classList.toggle('fit')?'폭 맞춤':'한 장 보기';area.scrollTop=0;});
    book.onchange=()=>choose('cover');page.onchange=()=>show(page.selectedIndex);
    img.onerror=()=>{img.hidden=true;error.hidden=false;};
    bar.append(book,page,prev,nextPage,zoom,button('닫기',()=>reader.close()));
    area.append(img,error);reader.append(bar,area);document.head.append(styles);document.body.append(reader);
    function openBook(chapterOnly){
      if(reader.open)return;
      const id=activeStage(),index=campaignStages.indexOf(id);
      if(index<0)return;
      book.value=campaignId;
      // Existing pack keys for these scenes are offset by one. Match the artwork.
      const scenes={protection_racket:'ch1_intro_02',the_raft_breakout:'scen_protection_racket',art_museum_heist:'scen_raft_breakout',the_getaway:'scen_art_museum_heist',stop_the_presses:'scen_the_getaway',kingpin:'scen_stop_the_presses'};
      const first=flexible?scenes[id]:'ch'+(index+1)+'_intro_01';
      if(!books[campaignId][1].includes(first))return;
      choose(first,chapterOnly);
      reader.showModal();
    }
    const read=button('만화 보기',()=>openBook(false));
    let lastChapter='';
    openChapterWhenReady=()=>{
      const id=activeStage();
      if(!read.isConnected||!rewardReviewed||!campaignStages.includes(id)||id===lastChapter||reader.open||settingsDialog.open)return;
      lastChapter=id;
      openBook(true);
    };
    settingsDialog.addEventListener('close',openChapterWhenReady);
    for(const id of ['#set-content','#split-scenarios']){
      q(id).addEventListener('click',()=>queueMicrotask(openChapterWhenReady));
    }
    read.id='ml-read';
    pack.installed().then(ok=>{
      if(!ok)return;
      header.insertBefore(read,steps);
      openChapterWhenReady();
    }).catch(()=>{});
  }
  window.MarvelSetup={back:()=>{if(comicDialog?.open){comicDialog.close();return true;}if(settingsDialog.open){settingsDialog.close();return true;}if(preview.open){preview.close();return true;}if(stage){go(stage-1);return true;}return false;}};
  image(himage,'');annotate();go(0);
})();
