# 우리 집 출산 준비 · 웹 버전 설치

정적 웹사이트와 기존 Supabase 프로젝트 하나로 돌아가는 구성입니다.
새 Supabase 프로젝트는 필요 없습니다. 이 앱의 테이블·함수·사진 폴더 이름이 모두 `uj_`로 시작해서 기존 앱과 겹치지 않습니다.

```
urijip/                  저장소 루트가 곧 웹사이트
├─ index.html            앱
├─ config.js             Supabase 주소와 공개 키
├─ uj.js                 Supabase 연결
├─ privacy.html          개인정보 처리방침 (노란 칸 채우기)
├─ assets/ icons/ vendor/
├─ supabase/schema.sql   데이터베이스·접근 규칙·사진 저장소
└─ tools/build_web.py    앱 수정 후 index.html 다시 만들 때
```

---

## 1. 데이터베이스 만들기 (5분)

1. Supabase 대시보드에서 쓸 프로젝트 열기
2. 왼쪽 **SQL Editor** → New query
3. `supabase/schema.sql` 내용 전체 붙여 넣고 **Run**
4. **Table Editor**에 `uj_docs`, `uj_families`, `uj_members`가 보이면 완료

## 2. 연결 정보 넣기

1. **Project Settings → API** (새 대시보드는 **API Keys**)
2. Project URL과 `anon` 공개 키(또는 `publishable` 키)를 복사
3. `config.js`의 `url`, `anonKey`에 붙여 넣기

`service_role` 키(또는 `secret` 키)는 절대 넣지 않습니다.

## 3. 로그인 설정

먼저 **Authentication → URL Configuration**에서
- **Site URL**: 배포할 주소 (예: `https://urijip.vercel.app`)
- **Redirect URLs**: 위 주소와 `http://localhost:5500` 추가

모든 소셜 로그인의 콜백 주소는 같습니다.
`https://<프로젝트ID>.supabase.co/auth/v1/callback`

### 3-1. 카카오
1. [Kakao Developers](https://developers.kakao.com) → 내 애플리케이션 → 앱 만들기
2. **앱 설정 → 플랫폼 → Web**: 배포 주소 등록
3. **카카오 로그인**: 활성화 ON, Redirect URI에 위 콜백 주소
4. **동의항목**: 닉네임, 프로필 사진
5. **보안**: Client Secret 코드 생성 후 활성화
6. Supabase **Authentication → Sign In / Providers → Kakao**: REST API 키를 Client ID로, Client Secret 입력, 저장

이메일 항목(account_email)은 비즈앱만 받을 수 있습니다.
- 이메일 없이 쓰기: Supabase Kakao 설정에서 **Allow users without an email** 켜고, `config.js`의 `kakaoScopes` 줄 주석 해제
- 그래도 KOE205 오류가 나면: 카카오 앱을 **개인 개발자 비즈앱**으로 전환하고 account_email 동의항목 추가

### 3-2. 구글
1. [Google Cloud Console](https://console.cloud.google.com) → 프로젝트 선택
2. **OAuth 동의 화면** 작성 (앱 이름, 지원 이메일, 개인정보 처리방침 주소)
3. **사용자 인증 정보 → OAuth 클라이언트 ID → 웹 애플리케이션**
4. 승인된 리디렉션 URI에 위 콜백 주소
5. Supabase **Providers → Google**에 Client ID와 Secret 입력

### 3-3. 애플
Apple Developer Program 유료 멤버십이 있어야 합니다. 없으면 `config.js`의 `providers`에서 `'apple'`을 빼면 버튼이 사라집니다.
설정 순서: [Supabase 문서 · Login with Apple](https://supabase.com/docs/guides/auth/social-login/auth-apple)

### 3-4. 이메일 링크
기본으로 켜져 있습니다. 다만 Supabase 기본 메일 발송은 시간당 몇 통으로 제한되어 실제 서비스에는 부족합니다.
**Authentication → Emails → SMTP Settings**에서 Resend, Brevo 같은 메일 서비스 연결을 권장합니다.
메일 문구는 **Email Templates → Magic Link**에서 한국어로 바꿀 수 있습니다.

## 4. 배포

저장소 루트를 그대로 씁니다. 빌드 과정 없음.

- **GitHub Pages** (사용 중): 주소 `https://kjinlee.github.io/urijip/` · `main`에 올리면 1~2분 뒤 반영
- **Vercel**: Add New Project → GitHub 저장소 `urijip` 선택 → Deploy (설정 변경 없음)
- **Netlify**: Add new site → GitHub 저장소 연결
- **Cloudflare Pages**: Create → Pages → GitHub 저장소 연결

배포 주소가 정해지면
1. Supabase Site URL / Redirect URLs
2. 카카오 플랫폼 Web 도메인
3. `privacy.html`의 노란 칸
을 실제 값으로 바꿉니다.

내 컴퓨터에서 먼저 보려면: 저장소 폴더에서 `python3 -m http.server 5500` → http://localhost:5500

## 5. 동작 확인

- [ ] 로그인 없이 준비물 체크 → 로그인 → 마이 화면에 '로그인됨' 표시, 체크가 그대로 남아 있음
- [ ] 다른 기기에서 같은 계정으로 로그인 → 같은 체크·방·일기
- [ ] 기록 → 가족 다이어리 → 가족 만들기 → 코드를 다른 계정에서 입력 → 서로 글이 보임
- [ ] 커뮤니티 글쓰기 → 다른 계정에서 보임
- [ ] 마이 → 회원 탈퇴 → 다시 로그인하면 빈 상태

## 알아둘 점

- **용량**: 기존 프로젝트와 무료 한도를 나눠 씁니다 (데이터베이스 500MB, 파일 1GB). 사진은 900px로 줄여 올려서 장당 100~200KB 정도입니다.
- **일시정지**: 무료 프로젝트는 1주일 동안 사용이 없으면 멈춥니다. 기존 앱이나 이 앱 중 하나라도 쓰이면 유지됩니다.
- **공개 범위**: 일기·준비물은 본인만, 가족 다이어리는 같은 가족 코드만, 커뮤니티는 로그인한 모든 사람이 봅니다.
- **사진**: 무작위 주소의 공개 파일입니다. 주소를 아는 사람은 볼 수 있습니다. 더 엄격하게 하려면 비공개 버킷과 서명 URL로 바꿔야 합니다.
- **커뮤니티 관리**: 신고·숨김 기능은 아직 없습니다. 문제 글은 Table Editor의 `uj_docs`에서 `posts/<사용자ID>` 행을 직접 수정해야 합니다.
- **앱 수정 후**: Claude 아티팩트 쪽 앱(`index.html`)을 고친 뒤 `python3 tools/build_web.py <앱 폴더>`로 `index.html`을 다시 만듭니다.
