(async function MetalWordmark(root) {
  if (!root || root.dataset.bound) return;
  root.dataset.bound = 'true';
  const css = getComputedStyle(root);
  // Streamlit mounts this element while global stylesheet imports can still be pending.
  const assetDeadline = performance.now() + 10000;
  while (!css.getPropertyValue('--metal-stop-0').trim() ||
         !Array.from(document.fonts).some(face => face.family.includes('Michroma'))) {
    if (!root.isConnected || performance.now() > assetDeadline) return;
    await new Promise(resolve => setTimeout(resolve,160));
  }
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  const display = css.getPropertyValue('--font-display').split(',')[0].replace(/['"]/g,'').trim();
  const S = {fonts:{display}, type:{dw:400, dls:.005}, metal:{co:.9,fw:.35,fl:1,ml:1}};
  const isDark = false;
  const sorted = () => [0,.25,.58,1].map((pos,i)=>({pos,color:css.getPropertyValue('--metal-stop-'+i).trim()}));
  const clamp = (v,lo,hi)=>Math.max(lo,Math.min(hi,v));
  const debounce = (fn,ms)=>{let timer;return ()=>{clearTimeout(timer);timer=setTimeout(fn,ms);};};
  const canvas = root.querySelector('canvas');
  try { await document.fonts.load('400 100px "'+display+'"'); } catch { return; }
  if (!root.isConnected) return;
  const gl = canvas.getContext('webgl', {antialias: false, alpha: true, premultipliedAlpha: true}) ||
             canvas.getContext('experimental-webgl');
  let glReady = false, U = {}, maskTex, gradTex;
  let W = 0, H = 0, fsPx = 0, sc = 1;
  const TEXT = 'SceneSound';
  const N = 20;

  function compile(type, src) {
    const s = gl.createShader(type);
    gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) { console.error(gl.getShaderInfoLog(s)); return null; }
    return s;
  }
  function blurH(s, d, W, H, r) {
    const inv = 1 / (2 * r + 1);
    for (let y = 0; y < H; y++) {
      const o = y * W;
      let sum = s[o] * (r + 1);
      for (let x = 1; x <= r; x++) sum += s[o + Math.min(x, W - 1)];
      for (let x = 0; x < W; x++) {
        d[o + x] = sum * inv;
        sum += s[o + Math.min(x + r + 1, W - 1)] - s[o + Math.max(x - r, 0)];
      }
    }
  }
  function blurV(s, d, W, H, r) {
    const inv = 1 / (2 * r + 1);
    for (let x = 0; x < W; x++) {
      let sum = s[x] * (r + 1);
      for (let y = 1; y <= r; y++) sum += s[Math.min(y, H - 1) * W + x];
      for (let y = 0; y < H; y++) {
        d[y * W + x] = sum * inv;
        sum += s[Math.min(y + r + 1, H - 1) * W + x] - s[Math.max(y - r, 0) * W + x];
      }
    }
  }
  function blur3(src, W, H, r) {
    let a = new Float32Array(src), b = new Float32Array(W * H);
    for (let i = 0; i < 3; i++) { blurH(a, b, W, H, r); blurV(b, a, W, H, r); }
    return a;
  }
  function makeTex(unit) {
    const t = gl.createTexture();
    gl.activeTexture(gl.TEXTURE0 + unit);
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    return t;
  }

  if (gl) {
    const vs = compile(gl.VERTEX_SHADER, "\nattribute vec2 aPos;\nvoid main(){ gl_Position = vec4(aPos, 0.0, 1.0); }\n");
    const fs = compile(gl.FRAGMENT_SHADER, "\n#ifdef GL_FRAGMENT_PRECISION_HIGH\nprecision highp float;\n#else\nprecision mediump float;\n#endif\n\n#define N 20\n\nuniform sampler2D uTex;\nuniform sampler2D uGrad;\nuniform vec2  uRes;\nuniform float uFs;\nuniform float uTime;\nuniform vec3  uTP[N];\nuniform vec2  uTV[N];\nuniform vec4  uRip;\nuniform vec3  uL;\nuniform float uFluid;\nuniform float uMelt;\nuniform float uColor;\nuniform float uFlow;\nuniform float uRim;    // edge darkening floor: low on light pages, high on dark pages\nuniform float uSh;     // drop shadow strength (0 on dark pages)\n\nvec3 T(vec2 p){ return texture2D(uTex, p / uRes).rgb; }\n\nvec3 env(vec3 r){\n  float y = r.y;\n  vec3 sky = mix(vec3(.55,.60,.70), vec3(.97,.98,1.0), smoothstep(0.0, .9, y));\n  vec3 gnd = mix(vec3(.05,.06,.09), vec3(.42,.46,.54), smoothstep(-.9, -.02, y));\n  vec3 c = mix(gnd, sky, smoothstep(-.06, .06, y));\n  float hz = (y - .02) * 7.0;\n  c *= 1.0 - .65 * exp(-hz * hz);\n  c += .55 * smoothstep(.88, .99,  dot(r, normalize(vec3( .80, .35, .5))));\n  c += .45 * smoothstep(.90, .995, dot(r, normalize(vec3(-.85, .10, .5))));\n  c += 1.4 * pow(max(dot(r, uL), 0.0), 48.0);\n  return c;\n}\n\nfloat hn(vec3 m, float b){ return mix(m.g * .5 + m.b * .5, m.b, b); }\n\nvoid main(){\n  vec2 p = gl_FragCoord.xy;\n\n  vec2  disp = vec2(0.0);\n  float e = 0.0;\n  for (int i = 0; i < N; i++){\n    vec3 tp = uTP[i];\n    vec2 tv = uTV[i];\n    float age = tp.z;\n    float w = exp(-age * 2.2) * smoothstep(0.0, .06, age);\n    vec2 d = p - tp.xy;\n    float s = uFs * (.32 + age * .28);\n    float f = exp(-dot(d, d) / (2.0 * s * s));\n    disp += tv * w * f;\n    e += length(tv) / (uFs * .16) * w * f * .25;\n  }\n  disp *= uFluid;\n  e *= uMelt;\n\n  float k = 6.2832 / (uFs * .9);\n  float wob = clamp(e, 0.0, 1.5);\n  disp += vec2(sin(p.y * k * 1.3 + uTime * 2.3), cos(p.x * k * 1.1 - uTime * 1.9)) * uFs * .035 * wob * uFluid;\n  disp += vec2(sin(p.y * k * .8 + uTime * .9), cos(p.x * k * .6 + uTime * .7)) * uFs * .006;\n\n  vec2 rd = p - uRip.xy;\n  float rr = length(rd);\n  float front = uRip.z * uFs * 3.2;\n  float z = (rr - front) / (uFs * .35);\n  float ring = exp(-z * z) * exp(-uRip.z * 2.2);\n  disp += (rd / (rr + 1.0)) * ring * uRip.w * sin((rr - front) * 6.2832 / (uFs * .5)) * uFluid;\n\n  vec2 q = p - disp;\n\n  vec3 m = T(q);\n  float a = smoothstep(0.0, .7, e);\n  float b = smoothstep(.35, 1.3, e);\n  float h = mix(mix(m.r, m.g, a), m.b, b);\n  float thr = mix(.5, .24, b);\n  float aw  = mix(.07, .13, b);\n  float alpha = smoothstep(thr - aw, thr + aw, h);\n\n  float E = max(1.5, uFs * .012);\n  float hx1 = hn(T(q + vec2(E, 0.0)), b);\n  float hx0 = hn(T(q - vec2(E, 0.0)), b);\n  float hy1 = hn(T(q + vec2(0.0, E)), b);\n  float hy0 = hn(T(q - vec2(0.0, E)), b);\n  float K = 6.5 * (1.0 + b * .6);\n  vec3 n = normalize(vec3((hx0 - hx1) * K, (hy0 - hy1) * K, 1.0));\n\n  vec3 r = reflect(vec3(0.0, 0.0, -1.0), n);\n  vec2 sp = p / uRes - .5;\n  r = normalize(r + vec3(sp.x * .35, sp.y * .7, 0.0));\n  vec3 c = env(r);\n  float rim = smoothstep(thr - .02, thr + .32, h);\n  c *= mix(uRim, 1.0, rim);\n  c *= vec3(.98, .99, 1.02);\n\n  float lum = clamp(dot(c, vec3(.299, .587, .114)), 0.0, 1.0);\n  float sPos = clamp(((q.x / uRes.x) - .1) / .8 + (q.y / uRes.y - .5) * .14 + sin(uTime * .25) * .03, 0.0, 1.0);\n  float tt = mix(lum, sPos, uFlow);\n  vec3 tint = texture2D(uGrad, vec2(tt, .5)).rgb;\n  vec3 colored = tint * mix(1.0, .5 + .85 * lum, uFlow);\n  colored = mix(colored, vec3(1.0), smoothstep(.8, 1.0, lum) * .5);\n  c = mix(c, colored, uColor);\n\n  float sh = T(q + vec2(-uFs * .02, uFs * .09)).b;\n  float shA = sh * .24 * uSh;\n  vec3 shC = vec3(.10, .12, .20);\n  vec3 rgb = c * alpha + shC * shA * (1.0 - alpha);\n  float oa = alpha + shA * (1.0 - alpha);\n  gl_FragColor = vec4(rgb, oa);\n}\n");
    if (vs && fs) {
      const prog = gl.createProgram();
      gl.attachShader(prog, vs); gl.attachShader(prog, fs); gl.linkProgram(prog);
      if (gl.getProgramParameter(prog, gl.LINK_STATUS)) {
        gl.useProgram(prog);
        const buf = gl.createBuffer();
        gl.bindBuffer(gl.ARRAY_BUFFER, buf);
        gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1, 1,-1, -1,1, 1,1]), gl.STATIC_DRAW);
        const aPos = gl.getAttribLocation(prog, 'aPos');
        gl.enableVertexAttribArray(aPos);
        gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0);
        ['uTex','uGrad','uRes','uFs','uTime','uTP','uTV','uRip','uL','uFluid','uMelt','uColor','uFlow','uRim','uSh']
          .forEach(n => U[n] = gl.getUniformLocation(prog, n));
        maskTex = makeTex(0); gradTex = makeTex(1);
        gl.uniform1i(U.uTex, 0); gl.uniform1i(U.uGrad, 1);
        gl.activeTexture(gl.TEXTURE0);
        glReady = true;
      } else console.error(gl.getProgramInfoLog(prog));
    }
  }
  if (!glReady) return;

  function build() {
    if (!glReady) return;
    const vw = Math.max(280, root.clientWidth);
    sc = Math.min(window.devicePixelRatio || 1, 1.5);
    const maxFs = 190 * sc;
    const fam = `"${S.fonts.display}", sans-serif`;
    const dw = S.type.dw;

    const m = document.createElement('canvas').getContext('2d');
    m.font = `${dw} 100px ${fam}`;
    if ('letterSpacing' in m) m.letterSpacing = (S.type.dls * 100) + 'px';
    const w100 = m.measureText(TEXT).width;
    fsPx = Math.min((vw * sc * 0.8) / (w100 / 100), maxFs);
    W = Math.round(vw * sc);
    H = Math.round(fsPx * 2.6);

    const c2 = document.createElement('canvas');
    c2.width = W; c2.height = H;
    const ctx = c2.getContext('2d', {willReadFrequently: true});
    ctx.fillStyle = '#000'; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = '#fff';
    ctx.font = `${dw} ${fsPx}px ${fam}`;
    if ('letterSpacing' in ctx) ctx.letterSpacing = (S.type.dls * fsPx) + 'px';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'alphabetic';
    const tm = ctx.measureText(TEXT);
    const asc = tm.actualBoundingBoxAscent || fsPx * .75;
    const desc = tm.actualBoundingBoxDescent || 0;
    ctx.fillText(TEXT, W / 2, H / 2 + (asc - desc) / 2);

    const img = ctx.getImageData(0, 0, W, H).data;
    const base = new Float32Array(W * H);
    for (let i = 0; i < W * H; i++) base[i] = img[i * 4] / 255;
    const b1 = blur3(base, W, H, Math.max(1, Math.round(fsPx * .02)));
    const b2 = blur3(base, W, H, Math.max(2, Math.round(fsPx * .05)));

    const out = new Uint8Array(W * H * 4);
    for (let sy = 0; sy < H; sy++) {
      const dy = H - 1 - sy;
      for (let x = 0; x < W; x++) {
        const si = sy * W + x, di = (dy * W + x) * 4;
        out[di] = base[si] * 255; out[di + 1] = b1[si] * 255; out[di + 2] = b2[si] * 255; out[di + 3] = 255;
      }
    }
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, maskTex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, W, H, 0, gl.RGBA, gl.UNSIGNED_BYTE, out);

    canvas.width = W; canvas.height = H;
    canvas.style.width = (W / sc) + 'px';
    canvas.style.height = (H / sc) + 'px';
    root.parentElement.style.setProperty('--pull', Math.round((H / sc) * 0.2) + 'px');
    gl.viewport(0, 0, W, H);
    gl.uniform2f(U.uRes, W, H);
    gl.uniform1f(U.uFs, fsPx);
  }


  const lutC = document.createElement('canvas'); lutC.width = 256; lutC.height = 1;
  const lutX = lutC.getContext('2d', {willReadFrequently: true});
  let lut = new Uint8Array(256 * 4);
  function uploadLut() {
    const g = lutX.createLinearGradient(0, 0, 256, 0);
    sorted().forEach(s => g.addColorStop(clamp(s.pos, 0, 1), s.color));
    lutX.clearRect(0, 0, 256, 1);
    lutX.fillStyle = g; lutX.fillRect(0, 0, 256, 1);
    lut = new Uint8Array(lutX.getImageData(0, 0, 256, 1).data.buffer.slice(0));
    if (!glReady) return;
    gl.activeTexture(gl.TEXTURE1);
    gl.bindTexture(gl.TEXTURE_2D, gradTex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 256, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, lut);
    gl.activeTexture(gl.TEXTURE0);
  }

  build();
  uploadLut();
  root.classList.add('webgl');
  const resize = new ResizeObserver(debounce(build,160));
  resize.observe(root);
  let raf = 0, visible = false;
  const P = {x: W / 2, y: H / 2}, V = {x: 0, y: 0}, target = {x: W / 2, y: H / 2};
  let lastMove = -1e9, rip = null, trail = [], acc = 0;

  function toCanvas(e) {
    const r = canvas.getBoundingClientRect();
    if (!r.width) return;
    const sx = canvas.width / r.width, sy = canvas.height / r.height;
    target.x = clamp((e.clientX - r.left) * sx, -.1 * W, 1.1 * W);
    target.y = clamp((r.bottom - e.clientY) * sy, -.8 * H, 1.8 * H);
    lastMove = performance.now();
  }
  const ignore = e => e.target.closest && e.target.closest('.panel');
  root.addEventListener('pointermove', e => { if (!ignore(e)) toCanvas(e); });
  root.addEventListener('pointerdown', e => {
    if (ignore(e)) return;
    toCanvas(e);
    const r = canvas.getBoundingClientRect();
    if (e.clientY > r.top - 40 && e.clientY < r.bottom + 40) rip = {x: target.x, y: target.y, t: performance.now()};
  });

  const tpArr = new Float32Array(N * 3), tvArr = new Float32Array(N * 2);
  let last = performance.now();
  function frame(now) {
    raf = requestAnimationFrame(frame);
    const reduce = motion.matches;
    const dt = Math.min(.033, Math.max(.001, (now - last) / 1000));
    last = now;
    if (document.hidden) return;
    const t = now / 1000;

    let tx = target.x, ty = target.y;
    if (now - lastMove > 2600) {
      const gx = reduce ? .5 : .5 + .4 * Math.sin(t * .55);
      const gy = reduce ? .5 : .5 + .34 * Math.sin(t * .83 + 1.2) + .08 * Math.sin(t * 1.9);
      tx = gx * W; ty = gy * H;
    }
    const Ks = 58, Cs = 9;
    V.x += ((tx - P.x) * Ks - V.x * Cs) * dt;
    V.y += ((ty - P.y) * Ks - V.y * Cs) * dt;
    P.x += V.x * dt; P.y += V.y * dt;

    for (const q of trail) q.age += dt;
    trail = trail.filter(q => q.age < 1.2);
    acc += dt;
    if (acc >= .05) {
      acc = 0;
      let vx = V.x * .04, vy = V.y * .04;
      const len = Math.hypot(vx, vy), mx = fsPx * .16;
      if (len > mx) { vx *= mx / len; vy *= mx / len; }
      trail.push({x: P.x, y: P.y, vx, vy, age: 0});
      if (trail.length > N) trail.shift();
    }
    for (let i = 0; i < N; i++) {
      const q = trail[i];
      if (q) {
        tpArr[i*3] = q.x; tpArr[i*3+1] = q.y; tpArr[i*3+2] = q.age;
        tvArr[i*2] = q.vx; tvArr[i*2+1] = q.vy;
      } else {
        tpArr[i*3] = 0; tpArr[i*3+1] = 0; tpArr[i*3+2] = 99;
        tvArr[i*2] = 0; tvArr[i*2+1] = 0;
      }
    }
    let lx = (P.x / W - .5) * 1.8, ly = (P.y / H - .5) * 1.1 + .35, lz = .75;
    const ll = Math.hypot(lx, ly, lz);
    lx /= ll; ly /= ll; lz /= ll;

    let rx = 0, ry = 0, rt2 = 99, ra = 0;
    if (rip) {
      rt2 = (now - rip.t) / 1000;
      if (rt2 < 3) { rx = rip.x; ry = rip.y; ra = fsPx * .09; } else rip = null;
    }
    gl.uniform1f(U.uTime, t);
    gl.uniform3fv(U.uTP, tpArr);
    gl.uniform2fv(U.uTV, tvArr);
    gl.uniform4f(U.uRip, rx, ry, rt2, ra);
    gl.uniform3f(U.uL, lx, ly, lz);
    gl.uniform1f(U.uFluid, S.metal.fl * (reduce ? .5 : 1));
    gl.uniform1f(U.uMelt, S.metal.ml);
    gl.uniform1f(U.uColor, S.metal.co);
    gl.uniform1f(U.uFlow, S.metal.fw);
    gl.uniform1f(U.uRim, isDark ? .85 : .42);
    gl.uniform1f(U.uSh, isDark ? 0 : 1);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  }

  function sync() {
    cancelAnimationFrame(raf);
    if (visible && !document.hidden && root.isConnected) {
      last = performance.now();
      raf=requestAnimationFrame(frame);
    }
  }
  const observer=new IntersectionObserver(entries=>{visible=entries[0].isIntersecting;sync();});
  observer.observe(root);
  document.addEventListener('visibilitychange',sync);
  function dispose(){
    cancelAnimationFrame(raf); observer.disconnect(); resize.disconnect();
    document.removeEventListener('visibilitychange',sync); removal.disconnect();
    root.classList.remove('webgl');
  }
  const removal=new MutationObserver(()=>{if(!root.isConnected) dispose();});
  removal.observe(document.body,{subtree:true,childList:true});
  canvas.addEventListener('webglcontextlost',dispose,{once:true});
})(document.querySelector('.wordmark-host'));
