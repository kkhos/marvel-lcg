(() => {
  'use strict';
  const books = {
  "rise_of_red_skull": [
    "레드 스컬의 부상",
    [
      "cover",
      "ch1_intro_01",
      "ch2_intro_01",
      "ch3_intro_01",
      "ch3_intro_02",
      "ch4_intro_01",
      "ch5_intro_01",
      "ch5_intro_02",
      "ending_01"
    ]
  ],
  "galaxys_most_wanted": [
    "은하계 최고 수배자",
    [
      "cover",
      "ch1_intro_01",
      "ch1_intro_02",
      "ch2_intro_01",
      "ch3_intro_01",
      "ch4_intro_01",
      "ch5_intro_01",
      "ch5_intro_02",
      "ending_01"
    ]
  ],
  "mad_titans_shadow": [
    "매드 타이탄의 그림자",
    [
      "cover",
      "ch1_intro_01",
      "ch2_intro_01",
      "ch2_intro_02",
      "ch3_intro_01",
      "ch3_intro_02",
      "ch4_intro_01",
      "ch4_intro_02",
      "ch5_intro_01",
      "ch5_intro_02",
      "ending_01"
    ]
  ],
  "sinister_motives": [
    "시니스터 모티브",
    [
      "cover",
      "ch1_intro_01",
      "ch1_intro_02",
      "ch2_intro_01",
      "ch3_intro_01",
      "ch4_intro_01",
      "ch5_intro_01",
      "ending_01",
      "ending_02"
    ]
  ],
  "mutant_genesis": [
    "뮤턴트 제네시스",
    [
      "cover",
      "ch1_intro_01",
      "ch2_intro_01",
      "ch3_intro_01",
      "ch4_intro_01",
      "ch4_intro_02",
      "ch5_intro_01",
      "ending_01",
      "ending_02"
    ]
  ],
  "next_evolution": [
    "넥스트 에볼루션",
    [
      "cover",
      "ch1_intro_01",
      "ch2_intro_01",
      "ch3_intro_01",
      "ch4_intro_01",
      "ch5_intro_01",
      "ending_01",
      "ending_02"
    ]
  ],
  "age_of_apocalypse": [
    "에이지 오브 아포칼립스",
    [
      "cover",
      "ch1_intro_01",
      "ch2_intro_01",
      "ch2_intro_02",
      "ch3_intro_01",
      "ch4_intro_01",
      "ch5_intro_01",
      "ch5_intro_02",
      "ending_01"
    ]
  ],
  "agents_of_shield": [
    "에이전트 오브 쉴드",
    [
      "cover",
      "ch1_intro_01",
      "ch2_intro_01",
      "ch3_intro_01",
      "ch4_intro_01",
      "ch5_intro_01",
      "ch5_intro_02",
      "ending_01",
      "ending_02"
    ]
  ],
  "fear_no_evil": [
    "피어 노 이블",
    [
      "cover",
      "ch1_intro_01",
      "ch1_intro_02",
      "nyc_map",
      "scen_protection_racket",
      "scen_raft_breakout",
      "scen_art_museum_heist",
      "scen_the_getaway",
      "scen_stop_the_presses",
      "ending_01"
    ]
  ],
  "civil_war": [
    "시빌 워 (스페셜)",
    [
      "cover",
      "cw_01",
      "cw_02",
      "cw_03",
      "cw_04"
    ]
  ]
};
  const path = (id, key) => id + (key === 'cover' ? '/' : '/en/') + key + '.webp';
  const paths = Object.entries(books).flatMap(([id, [, pages]]) => pages.map(k => path(id, k)));
  const limit = 48 * 1024 * 1024;
  const crcTable = Uint32Array.from({length:256}, (_, n) => {
    for (let i=0; i<8; i++) n = (n >>> 1) ^ ((n & 1) ? 0xedb88320 : 0);
    return n;
  });
  function crc32(bytes) {
    let n = 0xffffffff;
    for (const b of bytes) n = (n >>> 8) ^ crcTable[(n ^ b) & 255];
    return (~n) >>> 0;
  }
  // Accept only the distributed ZIP_STORED layout. No filesystem extraction.
  function parse(buffer) {
    const view = new DataView(buffer), end = buffer.byteLength - 22;
    const u32 = p => view.getUint32(p,true), u16 = p => view.getUint16(p,true);
    const check = ok => { if (!ok) throw Error('invalid comic pack'); };
    check(end >= 0 && buffer.byteLength <= limit && u32(end) === 0x06054b50 &&
      u16(end+10) === paths.length && u16(end+20) === 0);
    const start = u32(end+16), files = new Map(), expected = new Set(paths);
    let offset = 0;
    for (let i=0; i<paths.length; i++) {
      check(u32(offset) === 0x04034b50 && u16(offset+6) === 0 && u16(offset+8) === 0);
      const size = u32(offset+18), len = u16(offset+26);
      const name = new TextDecoder().decode(new Uint8Array(buffer, offset+30, len));
      const pos = offset + 30 + len + u16(offset+28);
      check(expected.delete(name) && size === u32(offset+22) && size >= 16 &&
        size <= 2*1024*1024 && pos+size <= start && u32(pos) === 0x46464952 &&
        u32(pos+8) === 0x50424557 && u32(pos+4)+8 === size);
      const bytes = new Uint8Array(buffer, pos, size);
      check(crc32(bytes) === u32(offset+14));
      files.set(name, new Blob([bytes], {type:'image/webp'}));
      offset = pos+size;
    }
    check(offset === start && start+u32(end+12) === end && u32(start) === 0x02014b50);
    return files;
  }
  function storage(key, files) {
    return new Promise((resolve,reject) => {
      const req = indexedDB.open('mc-campaign-comics',1);
      req.onupgradeneeded = () => req.result.createObjectStore('pages');
      req.onerror = () => reject(req.error);
      req.onsuccess = () => {
        const db = req.result;
        try {
          const tx = db.transaction('pages',files ? 'readwrite' : 'readonly');
          const store = tx.objectStore('pages');
          tx.onabort = () => reject(tx.error);
          if (files) {
            for (const [name, blob] of files) store.put(blob,name);
            store.put(true,'installed-v1');
          }
          const result = store.get(key);
          tx.oncomplete = () => resolve(result.result);
        } catch (e) { reject(e); }
        finally { db.close(); }
      };
    });
  }
  const installed = () => storage('installed-v1');
  window.MCComicPack = {books, paths, installed, get:(id,key)=>storage(path(id,key))};
  const input = document.getElementById('comic-pack-file');
  if (!input) return;
  const button = document.getElementById('comic-pack-install');
  const status = document.getElementById('comic-pack-status');
  const success = '설치 완료 · 캠페인 10종 · 이미지 88장';
  installed().then(ok=>{if(!button.disabled) status.textContent=ok?success:'설치된 만화팩 없음';})
    .catch(()=>status.textContent='기기 저장소에 접근할 수 없습니다.');
  button.onclick = () => input.click();
  input.onchange = async () => {
    const file = input.files[0];
    if (!file) return;
    button.disabled = true;
    status.textContent = '만화팩 확인 중…';
    try {
      if (file.size > limit) throw Error();
      const files = parse(await file.arrayBuffer());
      for (const blob of files.values()) {
        const image = await createImageBitmap(blob);
        image.close();
      }
      await storage('installed-v1',files);
      status.textContent = success;
    } catch {
      status.textContent = '설치 실패 · 원본 만화 ZIP과 저장 공간을 확인하세요. 기존 데이터는 유지됩니다.';
    } finally { input.value=''; button.disabled=false; }
  };
})();
