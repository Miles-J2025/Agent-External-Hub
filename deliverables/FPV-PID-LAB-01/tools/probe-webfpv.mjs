// Run against the upstream candidate only. No browser, network or serial imports.
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { join } from "node:path";
import { createHash } from "node:crypto";
import assert from "node:assert/strict";
const root = process.argv[2], out = process.argv[3];
const wasm = readFileSync(join(root, "dist/sim.wasm"));
const hash = data => createHash("sha256").update(data).digest("hex");
const model = new WebAssembly.Module(wasm);
const template = readFileSync(join(root, "configs/betaflight-default.diff"), "utf8");
function trial(cfg) {
  const e = new WebAssembly.Instance(model, {env:{emscripten_notify_memory_growth(){}}}).exports;
  e._initialize();
  const src = Buffer.from(cfg);
  const buf = e.malloc(src.length + 1);
  const addr = e.malloc(65536);
  const bytes = Buffer.from(e.memory.buffer);
  src.copy(bytes, buf);
  assert.equal(e.sim_init(buf, src.length), 0);
  assert.equal(e.sim_reset(), 0);
  const key = e.malloc(32);
  bytes.write("p_roll\0", key);
  const n = e.sim_bf_get(key, addr, 64);
  const p = bytes.toString("utf8",addr,addr+n).replaceAll("\0","");
  const trace = [];
  for(let i=0;i<700;i++) {
    assert.equal(e.sim_input(i/1000, i>=200 && i<500 ? .35 : 0, 0, 0, .26),0);
    assert.equal(e.sim_step(1),0);
    assert.equal(e.sim_state(addr,20),0);
    trace.push(...new Float64Array(e.memory.buffer,addr,20));
  }
  assert.ok(trace.every(Number.isFinite));
  return {p, sha256:hash(Buffer.from(new Float64Array(trace).buffer)),
    roll250dps:trace[249*20+11]*180/Math.PI, roll530dps:trace[529*20+11]*180/Math.PI};
}
mkdirSync(out,{recursive:true});
const baseline = trial(template);
const config = template+"\nset simplified_pids_mode = OFF\nset p_roll = 22\n";
const edited = trial(config);
const path = join(out,"profile.diff");
writeFileSync(path, config);
const reboot = trial(readFileSync(path,"utf8"));
console.log(JSON.stringify({wasmSha256:hash(wasm),baseline,edited,reboot},null,2));
assert.equal(Number(edited.p),22);
assert.notEqual(baseline.p,edited.p);
assert.notEqual(baseline.roll250dps,edited.roll250dps);
assert.deepEqual(edited,reboot);
