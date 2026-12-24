// Serves the Here to There pages. No packages needed.
const http = require('http');
const fs = require('fs');
const path = require('path');

const ROOT = __dirname;
const PORT = process.env.PORT || 3000;
const TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.svg': 'image/svg+xml',
  '.ico': 'image/x-icon',
  '.txt': 'text/plain; charset=utf-8',
  '.xml': 'application/xml; charset=utf-8',
};

// Old pages that were replaced by the homepage quiz results.
const MOVED = {
  '/V2ForkLeavingJob.html': '/#left-job',
  '/V2ForkTurning26.html': '/#turning-26',
  '/V2ForkBaby.html': '/#new-baby',
  '/V2ForkMarriage.html': '/#marriage',
  '/V2ForkTurning65.html': '/#turning-65',
};

http.createServer((req, res) => {
  let p = decodeURIComponent((req.url || '/').split('?')[0].split('#')[0]);
  if (p === '/' || p === '') p = '/index.html';
  if (!path.extname(p)) p += '.html';
  if (Object.prototype.hasOwnProperty.call(MOVED, p)) { res.writeHead(301, { Location: MOVED[p] }); return res.end(); }
  const file = path.normalize(path.join(ROOT, p));
  if (!file.startsWith(ROOT + path.sep) || /(^|[\\/])\./.test(path.relative(ROOT, file)) ||
      ['server.js', 'package.json'].includes(path.basename(file))) {
    res.writeHead(404); return res.end('Not found');
  }
  fs.readFile(file, (err, data) => {
    if (err) {
      fs.readFile(path.join(ROOT, 'index.html'), (e2, home) => {
        res.writeHead(404, { 'Content-Type': 'text/html; charset=utf-8' });
        res.end(e2 ? 'Not found' : home);
      });
      return;
    }
    res.writeHead(200, { 'Content-Type': TYPES[path.extname(file)] || 'application/octet-stream', 'Cache-Control': 'no-cache' });
    res.end(data);
  });
}).listen(PORT, () => console.log('Here to There is running on port ' + PORT));
