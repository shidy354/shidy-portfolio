import { copyFileSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';

const site = 'https://shidy-portfolio.vercel.app';
const output = 'dist';
const pages = {
  'v2-home': '/',
  'v2-work': '/work',
  'v2-about': '/about',
  'v2-contact': '/contact',
  'v2-project': null,
};
const assets = new Set(['assets/mobile.css', 'assets/mobile.js', 'assets/uploads/about-portrait.jpg']);

function preparePage(html, route) {
  const title = html.match(/<title>([^<]+)<\/title>/i)[1];
  const description = html.match(/<meta name="description" content="([^"]+)"\s*\/?>(?=\s)/i)[1];
  const image = site + '/assets/uploads/about-portrait.jpg';
  return html
    .replace(/<link rel="canonical" href="[^"]*">/, route ? '<link rel="canonical" href="' + site + route + '">' : '')
    .replace(/<meta property="og:url" content="[^"]*">/, route ? '<meta property="og:url" content="' + site + route + '">' : '')
    .replace(/(<meta (?:property="og:title"|name="twitter:title") content=")[^"]*"/g, (_, start) => start + title + '"')
    .replace(/(<meta (?:property="og:description"|name="twitter:description") content=")[^"]*"/g, (_, start) => start + description + '"')
    .replace(/(<meta (?:property="og:image"|name="twitter:image") content=")[^"]*"/g, (_, start) => start + image + '"');
}

rmSync(output, { recursive: true, force: true });
mkdirSync(output + '/assets/uploads', { recursive: true });

for (const [page, route] of Object.entries(pages)) {
  const html = readFileSync(page + '.html', 'utf8');
  for (const asset of html.match(/(?<![\w/])\/assets\/uploads\/[\w.-]+/g) ?? []) {
    assets.add(asset.slice(1));
  }
  const published = preparePage(html, route);
  const filename = route === '/' ? 'index' : route?.slice(1) ?? 'project-detail';
  writeFileSync(output + '/' + filename + '.html', published);
}

for (const asset of assets) {
  copyFileSync(asset, output + '/' + asset);
}
