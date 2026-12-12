// SPDX-License-Identifier: GPL-3.0-or-later
// Optional loopback origin for browsers with restricted local-file HID.
// Serve the one bundled HTML payload, never an arbitrary filesystem path.
import { createServer } from 'node:http';
import { readFileSync } from 'node:fs';
const bytes=readFileSync(process.argv[2]||'build/航迹FPV飞行与PID调试实验室.html');
const port=Number(process.argv[3]||8712);
createServer((req,res)=>{
  if(req.headers.host!=='127.0.0.1:'+port || !['GET','HEAD'].includes(req.method) ||
     !['/','/index.html','/'+encodeURIComponent('航迹FPV飞行与PID调试实验室.html')].includes(req.url)) {
    res.writeHead(404);res.end();return;
  }
  res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store',
    'X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Content-Length':bytes.length});
  res.end(req.method==='HEAD'?undefined:bytes);
}).listen(port,'127.0.0.1',()=>console.log('http://127.0.0.1:'+port+'/   Ctrl+C to stop'));
