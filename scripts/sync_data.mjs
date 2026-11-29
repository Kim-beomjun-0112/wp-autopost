// 연결 사이트의 최신 데이터를 저장소로 가져온다 (글 쓸 때 참고용)
//   node scripts/sync_data.mjs
// → data/races.json (run-42195.com 대회 목록)
import { writeFileSync, mkdirSync } from "node:fs";

mkdirSync("data", { recursive: true });

async function races() {
  const src = await (await fetch("https://run-42195.com/assets/js/data.js")).text();
  const RACES = new Function(src + ";return RACES;")();
  const slim = RACES.map((r) => ({
    id: r.id,
    title: r.title,
    region: r.region,
    date: r.date,
    location: r.location,
    price: r.price,
    courses: r.courses,
    applyPeriod: r.applyPeriod,
    applyUrl: r.applyUrl,
    description: r.description,
    page: `https://run-42195.com/race-detail.html?id=${r.id}`,
  }));
  slim.sort((a, b) => (a.date > b.date ? 1 : -1));
  writeFileSync("data/races.json", JSON.stringify(slim, null, 1));
  console.log(`races: ${slim.length}`);
}

await races();
