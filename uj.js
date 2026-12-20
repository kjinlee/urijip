/* 우리 집 출산 준비 · Supabase 연결
   앱 본문은 window.claude.use('db' | 'user' | 'assets') 로 저장소를 씀.
   이 파일이 그 자리를 Supabase로 채움. 설정은 config.js */
(function () {
  const cfg = window.UJ_CONFIG || {};
  if (!cfg.url || !cfg.anonKey || !window.supabase) { console.warn('config.js 설정 필요'); return; }
  const sb = window.supabase.createClient(cfg.url, cfg.anonKey, {
    auth: { persistSession: true, autoRefreshToken: true, detectSessionInUrl: true, flowType: 'pkce' },
  });
  const BUCKET = 'uj-photos';
  const UJ = window.UJ = { sb, providers: cfg.providers || ['kakao', 'google', 'apple'], session: null, familyId: null, familyCode: '', familyCount: 0 };
  let booted = false;

  const ready = (async () => {
    try {
      const { data } = await sb.auth.getSession();
      UJ.session = data.session || null;
      // 로그인 후 돌아온 주소의 ?code= 정리
      if (/[?&](code|error)=/.test(location.search)) history.replaceState(null, '', location.pathname + location.hash);
      if (UJ.session) await loadFamily();
    } catch (e) { UJ.session = null; }
    booted = true;
  })();
  sb.auth.onAuthStateChange((ev, s) => {
    if (!booted) return;
    if (ev === 'SIGNED_IN' && s && !UJ.session) location.reload();
    if (ev === 'SIGNED_OUT' && UJ.session) location.reload();
    if (ev === 'TOKEN_REFRESHED') UJ.session = s;
  });

  const uid = () => UJ.session && UJ.session.user.id;
  async function loadFamily() {
    const m = await sb.from('uj_members').select('family_id').eq('user_id', uid()).maybeSingle();
    UJ.familyId = (m.data && m.data.family_id) || null;
    UJ.familyCode = ''; UJ.familyCount = 0;
    if (UJ.familyId) {
      const [f, c] = await Promise.all([
        sb.from('uj_families').select('code').eq('id', UJ.familyId).maybeSingle(),
        sb.from('uj_members').select('user_id', { count: 'exact', head: true }).eq('family_id', UJ.familyId),
      ]);
      UJ.familyCode = (f.data && f.data.code) || '';
      UJ.familyCount = c.count || 0;
    }
  }
  UJ.label = () => {
    const u = UJ.session && UJ.session.user; if (!u) return '';
    const p = (u.app_metadata && u.app_metadata.provider) || 'email';
    const name = { kakao: '카카오', google: 'Google', apple: 'Apple', email: '이메일' }[p] || p;
    return u.email ? `${name} · ${u.email}` : `${name} 계정`;
  };
  const back = () => location.origin + location.pathname;
  UJ.signIn = async provider => {
    const options = { redirectTo: back() };
    if (provider === 'kakao' && cfg.kakaoScopes) options.scopes = cfg.kakaoScopes;
    const { error } = await sb.auth.signInWithOAuth({ provider, options });
    if (error) throw error;
  };
  UJ.signInEmail = async email => {
    const { error } = await sb.auth.signInWithOtp({ email, options: { emailRedirectTo: back() } });
    if (error) throw error;
  };
  UJ.signOut = async () => { await sb.auth.signOut(); location.reload(); };
  UJ.deleteAccount = async () => {
    const me = uid(); if (!me) return;
    try {
      const { data } = await sb.storage.from(BUCKET).list(me, { limit: 1000 });
      if (data && data.length) await sb.storage.from(BUCKET).remove(data.map(f => me + '/' + f.name));
    } catch (e) { }
    const { error } = await sb.rpc('uj_delete_account'); if (error) throw error;
    try { localStorage.clear(); } catch (e) { }
    await sb.auth.signOut(); location.replace(back());
  };
  async function afterFamily() { await loadFamily(); bumpAll(); }
  UJ.family = {
    create: async () => { const { error } = await sb.rpc('uj_create_family'); if (error) throw error; await afterFamily(); },
    join: async code => { const { error } = await sb.rpc('uj_join_family', { p_code: code }); if (error) throw error; await afterFamily(); },
    leave: async () => { const { error } = await sb.rpc('uj_leave_family'); if (error) throw error; await afterFamily(); },
  };

  /* ---- 문서 저장소 (앱이 쓰는 doc / collection 모양 그대로) ---- */
  const subs = new Set();
  let bumpT = 0;
  function bumpAll() { clearTimeout(bumpT); bumpT = setTimeout(() => subs.forEach(s => s.run()), 60); }
  const colOf = p => p.split('/').slice(0, -1).join('/');
  const snapDoc = (path, row) => ({ id: path.split('/').pop(), exists: !!row, data: () => (row ? row.data : undefined), metadata: { fromCache: false } });
  function watch(filter, run) {
    const sub = { run };
    subs.add(sub);
    let ch = null;
    try {
      ch = sb.channel('uj-' + Math.random().toString(36).slice(2))
        .on('postgres_changes', { event: '*', schema: 'public', table: 'uj_docs', filter }, () => run())
        .subscribe();
    } catch (e) { }
    run();
    return () => { subs.delete(sub); if (ch) sb.removeChannel(ch); };
  }
  function doc(path) {
    return {
      id: path.split('/').pop(),
      async set(data) {
        const col = colOf(path);
        const row = { path, col, owner: uid(), data, family_id: col === 'family' ? UJ.familyId : null, updated_at: new Date().toISOString() };
        const { error } = await sb.from('uj_docs').upsert(row);
        if (error) throw Object.assign(new Error(error.message), { code: /quota|space/i.test(error.message) ? 'quota_exceeded' : error.code });
        bumpAll();
      },
      async delete() { const { error } = await sb.from('uj_docs').delete().eq('path', path); if (error) throw error; bumpAll(); },
      async get() { const { data } = await sb.from('uj_docs').select('data').eq('path', path).maybeSingle(); return snapDoc(path, data); },
      onSnapshot(cb, onErr) {
        return watch('path=eq.' + path, async () => {
          const { data, error } = await sb.from('uj_docs').select('data').eq('path', path).maybeSingle();
          if (error) { onErr && onErr(error); return; }
          cb(snapDoc(path, data));
        });
      },
    };
  }
  function collection(col) {
    return {
      doc: id => doc(col + '/' + id),
      onSnapshot(cb, onErr) {
        return watch('col=eq.' + col, async () => {
          let q = sb.from('uj_docs').select('path,data').eq('col', col);
          if (col === 'family') { if (!UJ.familyId) q = q.eq('owner', uid()); else q = q.eq('family_id', UJ.familyId); }
          const { data, error } = await q.order('updated_at', { ascending: false }).limit(1000);
          if (error) { onErr && onErr(error); return; }
          cb({ docs: (data || []).map(r => snapDoc(r.path, r)), metadata: { fromCache: false } });
        });
      },
    };
  }
  const db = { doc, collection };
  const user = { id: async () => uid(), me: async () => ({ id: uid() }), profiles: async () => ({}), isOwner: async () => false, canEdit: async () => false };
  const assets = {
    async upload(blob) {
      const ext = { 'image/png': 'png', 'image/webp': 'webp' }[blob.type] || 'jpg';
      const name = uid() + '/' + (crypto.randomUUID ? crypto.randomUUID() : Date.now().toString(36) + Math.random().toString(36).slice(2)) + '.' + ext;
      const { error } = await sb.storage.from(BUCKET).upload(name, blob, { contentType: blob.type || 'image/jpeg', upsert: false });
      if (error) throw error;
      const { data } = sb.storage.from(BUCKET).getPublicUrl(name);
      return { id: name, url: data.publicUrl, sizeBytes: blob.size, contentType: blob.type };
    },
  };
  window.claude = { use: async name => { await ready; if (!UJ.session) return null; return ({ db, user, assets })[name] || null; } };
})();
