/* Supabase 연결 정보 · 대시보드 > Project Settings > API 에서 복사
   anonKey(공개 키)는 브라우저에 노출돼도 되는 키. service_role 키는 절대 넣지 말 것 */
window.UJ_CONFIG = {
  url: 'https://rjgphpemfoypocbwwfsj.supabase.co',
  anonKey: 'sb_publishable_EOTVDlG5CMDhEfD-MoAo7g_rpo45irV',
  // 설정을 마친 로그인만 남기기. 애플은 유료 개발자 멤버십이 있어야 쓸 수 있음
  providers: ['kakao', 'google'], // 애플 설정을 마치면 'apple' 추가
  // 카카오 로그인에서 KOE205 오류가 나면 아래 줄 주석을 풀어 이메일 없이 로그인 (README 3-1 참고)
  // kakaoScopes: 'profile_nickname profile_image',
};
