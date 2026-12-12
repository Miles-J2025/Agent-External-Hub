// SPDX-License-Identifier: GPL-3.0-or-later
// Bundle local, CSP-compatible classic scripts into a file:// application.
import { readFileSync,writeFileSync,mkdirSync } from 'node:fs';
import { dirname,resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';
import vm from 'node:vm';
const root=fileURLToPath(new URL('../',import.meta.url));
const read=file=>readFileSync(resolve(root,file),'utf8').replaceAll('\r\n','\n');
const out=resolve(process.argv[2]||'build/航迹FPV飞行与PID调试实验室.html');
if(out===resolve(root,'index.html')) throw Error('Use a separate output path');
let count=0;
const bundle=read('index.html')
  .replace(/<link rel="stylesheet" href="(app\/[\w.]+)">/g,(_,file)=>'<style>\n'+read(file)+'</style>')
  .replace(/<script src="(app\/[\w.]+)"><\/script>/g,(_,file)=>{
    const src=read(file); new vm.Script(src,{filename:file}); count++;
    if(/<\/script/i.test(src)) throw Error('Unescaped HTML end tag in '+file);
    return '<script>\n'+src+'</script>';
  });
if(!count||/(src|href)="(app\/|https?:)/.test(bundle)) throw Error('Incomplete offline bundle');
mkdirSync(dirname(out),{recursive:true}); writeFileSync(out,bundle);
console.log('Bundled',count,'scripts.',Buffer.byteLength(bundle),'bytes.',createHash('sha256').update(bundle).digest('hex'));
