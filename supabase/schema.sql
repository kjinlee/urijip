-- 우리 집 출산 준비 · Supabase 스키마
-- 기존 프로젝트에 그대로 붙여 넣어 실행. 모든 테이블·함수·버킷 이름이 uj_ 로 시작해서 기존 앱과 겹치지 않음.
-- 여러 번 실행해도 안전함.

-- 1. 문서 저장소 ------------------------------------------------------------
-- path 예시
--   data/users/{uid}/main               내 준비물·방·프로필 (나만)
--   data/users/{uid}/lists/diary/{id}   아기에게 쓰는 일기 (나만)
--   family/{uid}                        내가 쓴 가족 다이어리 (같은 가족만)
--   posts/{uid}                         내가 쓴 커뮤니티 글 (로그인한 모든 사람)
create table if not exists public.uj_docs (
  path        text primary key,
  col         text not null,
  owner       uuid not null default auth.uid() references auth.users (id) on delete cascade,
  family_id   uuid,
  data        jsonb not null default '{}'::jsonb,
  updated_at  timestamptz not null default now(),
  constraint uj_docs_col_matches check (col = regexp_replace(path, '/[^/]+$', ''))
);
create index if not exists uj_docs_col_idx on public.uj_docs (col);
create index if not exists uj_docs_family_idx on public.uj_docs (family_id) where family_id is not null;

-- 2. 가족 ------------------------------------------------------------------
create table if not exists public.uj_families (
  id          uuid primary key default gen_random_uuid(),
  code        text not null unique,
  created_by  uuid references auth.users (id) on delete set null,
  created_at  timestamptz not null default now()
);
create table if not exists public.uj_members (
  user_id     uuid primary key references auth.users (id) on delete cascade,
  family_id   uuid not null references public.uj_families (id) on delete cascade,
  joined_at   timestamptz not null default now()
);
create index if not exists uj_members_family_idx on public.uj_members (family_id);

alter table public.uj_docs     enable row level security;
alter table public.uj_families enable row level security;
alter table public.uj_members  enable row level security;

create or replace function public.uj_my_family() returns uuid
language sql stable security definer set search_path = public as $$
  select family_id from public.uj_members where user_id = auth.uid()
$$;

-- 3. 접근 규칙 --------------------------------------------------------------
drop policy if exists uj_docs_select on public.uj_docs;
create policy uj_docs_select on public.uj_docs for select to authenticated using (
  owner = auth.uid()
  or col = 'posts'
  or (col = 'family' and family_id is not null and family_id = public.uj_my_family())
);

drop policy if exists uj_docs_insert on public.uj_docs;
create policy uj_docs_insert on public.uj_docs for insert to authenticated with check (
  owner = auth.uid() and (
    path like 'data/users/' || auth.uid()::text || '/%'
    or (path = 'family/' || auth.uid()::text and (family_id is null or family_id = public.uj_my_family()))
    or path = 'posts/' || auth.uid()::text
  )
);

drop policy if exists uj_docs_update on public.uj_docs;
create policy uj_docs_update on public.uj_docs for update to authenticated
using (owner = auth.uid())
with check (
  owner = auth.uid() and (
    path like 'data/users/' || auth.uid()::text || '/%'
    or (path = 'family/' || auth.uid()::text and (family_id is null or family_id = public.uj_my_family()))
    or path = 'posts/' || auth.uid()::text
  )
);

drop policy if exists uj_docs_delete on public.uj_docs;
create policy uj_docs_delete on public.uj_docs for delete to authenticated using (owner = auth.uid());

drop policy if exists uj_families_select on public.uj_families;
create policy uj_families_select on public.uj_families for select to authenticated using (id = public.uj_my_family());

drop policy if exists uj_members_select on public.uj_members;
create policy uj_members_select on public.uj_members for select to authenticated
using (user_id = auth.uid() or family_id = public.uj_my_family());

grant select, insert, update, delete on public.uj_docs to authenticated;
grant select on public.uj_families, public.uj_members to authenticated;

-- 4. 가족 만들기 · 참여 · 나가기 · 탈퇴 ---------------------------------------
create or replace function public.uj_create_family() returns text
language plpgsql security definer set search_path = public as $$
declare fid uuid; c text;
begin
  if auth.uid() is null then raise exception '로그인 필요'; end if;
  if exists (select 1 from uj_members where user_id = auth.uid()) then raise exception '이미 가족에 연결됨'; end if;
  loop
    c := upper(substr(md5(gen_random_uuid()::text), 1, 6));
    exit when not exists (select 1 from uj_families where code = c);
  end loop;
  insert into uj_families (code, created_by) values (c, auth.uid()) returning id into fid;
  insert into uj_members (user_id, family_id) values (auth.uid(), fid);
  update uj_docs set family_id = fid where path = 'family/' || auth.uid()::text;
  return c;
end $$;

create or replace function public.uj_join_family(p_code text) returns text
language plpgsql security definer set search_path = public as $$
declare fid uuid; old uuid;
begin
  if auth.uid() is null then raise exception '로그인 필요'; end if;
  select id into fid from uj_families where code = upper(trim(p_code));
  if fid is null then raise exception '코드 확인 필요'; end if;
  select family_id into old from uj_members where user_id = auth.uid();
  insert into uj_members (user_id, family_id) values (auth.uid(), fid)
    on conflict (user_id) do update set family_id = excluded.family_id, joined_at = now();
  update uj_docs set family_id = fid where path = 'family/' || auth.uid()::text;
  if old is not null and old <> fid then
    delete from uj_families f where f.id = old and not exists (select 1 from uj_members m where m.family_id = old);
  end if;
  return upper(trim(p_code));
end $$;

create or replace function public.uj_leave_family() returns void
language plpgsql security definer set search_path = public as $$
declare old uuid;
begin
  select family_id into old from uj_members where user_id = auth.uid();
  delete from uj_members where user_id = auth.uid();
  update uj_docs set family_id = null where path = 'family/' || auth.uid()::text;
  if old is not null then
    delete from uj_families f where f.id = old and not exists (select 1 from uj_members m where m.family_id = old);
  end if;
end $$;

-- 계정 삭제: 문서·가족 연결은 연쇄 삭제. 사진 파일은 앱이 먼저 지움
create or replace function public.uj_delete_account() returns void
language plpgsql security definer set search_path = public as $$
begin
  if auth.uid() is null then raise exception '로그인 필요'; end if;
  perform public.uj_leave_family();
  delete from auth.users where id = auth.uid();
end $$;

revoke all on function public.uj_create_family(), public.uj_join_family(text), public.uj_leave_family(), public.uj_delete_account() from public, anon;
grant execute on function public.uj_create_family(), public.uj_join_family(text), public.uj_leave_family(), public.uj_delete_account(), public.uj_my_family() to authenticated;

-- 5. 실시간 반영 (다른 기기·가족 글 바로 보이기) --------------------------------
do $$ begin
  alter publication supabase_realtime add table public.uj_docs;
exception when duplicate_object then null; when undefined_object then null;
end $$;

-- 6. 사진 저장소 -------------------------------------------------------------
-- 공개 버킷: 파일 이름이 무작위라 주소를 아는 사람만 볼 수 있음. 올리기·지우기는 본인 폴더만
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('uj-photos', 'uj-photos', true, 5242880, array['image/jpeg', 'image/png', 'image/webp'])
on conflict (id) do nothing;

drop policy if exists uj_photos_insert on storage.objects;
create policy uj_photos_insert on storage.objects for insert to authenticated
with check (bucket_id = 'uj-photos' and (storage.foldername(name))[1] = auth.uid()::text);

drop policy if exists uj_photos_select on storage.objects;
create policy uj_photos_select on storage.objects for select to authenticated
using (bucket_id = 'uj-photos' and (storage.foldername(name))[1] = auth.uid()::text);

drop policy if exists uj_photos_delete on storage.objects;
create policy uj_photos_delete on storage.objects for delete to authenticated
using (bucket_id = 'uj-photos' and (storage.foldername(name))[1] = auth.uid()::text);
