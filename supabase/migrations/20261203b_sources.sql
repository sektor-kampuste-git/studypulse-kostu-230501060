-- StudyPulse şeması v2: kalıcı kaynaklar (pgvector) ve kaydedilen çalışmalar
-- Supabase SQL Editor'da bir kez çalıştırılır (v1'den sonra).
--
--   * PDF dosyasının kendisi saklanmaz; yalnızca metin parçaları, sayfa numaraları
--     ve anlam vektörleri saklanır. Kullanıcı bir kaynağı silince parçaları da silinir.
--   * Benzerlik araması veritabanında yapılır (match_chunks); fonksiyon "security invoker"
--     olduğu için RLS geçerlidir: kullanıcı yalnızca kendi parçalarında arar.

create extension if not exists vector with schema extensions;

-- 1) Not parçaları ---------------------------------------------------------------
create table if not exists public.chunks (
    id          uuid primary key default gen_random_uuid(),
    user_id     uuid not null default auth.uid() references auth.users (id) on delete cascade,
    course_id   uuid not null references public.courses (id) on delete cascade,
    file        text not null check (char_length(file) between 1 and 200),
    page        integer not null check (page >= 1),
    content     text not null check (char_length(content) between 1 and 5000),
    embedding   extensions.vector not null,
    created_at  timestamptz not null default now()
);
create index if not exists chunks_course_idx on public.chunks (course_id, file);

-- 2) Kaydedilen çalışmalar (özet, kısa sınav sonucu, bilgi kartları, çalışma planı) ---
create table if not exists public.saved_items (
    id          uuid primary key default gen_random_uuid(),
    user_id     uuid not null default auth.uid() references auth.users (id) on delete cascade,
    course_id   uuid not null references public.courses (id) on delete cascade,
    kind        text not null check (kind in ('summary', 'quiz', 'flashcards', 'plan', 'chat')),
    title       text not null check (char_length(title) between 1 and 200),
    payload     jsonb not null,
    created_at  timestamptz not null default now()
);
create index if not exists saved_items_course_idx on public.saved_items (course_id, created_at desc);

-- 3) Satır Düzeyinde Güvenlik -------------------------------------------------------
alter table public.chunks      enable row level security;
alter table public.saved_items enable row level security;

create policy "kendi parçaları" on public.chunks
    for all using ((select auth.uid()) = user_id)
    with check (
        (select auth.uid()) = user_id
        and exists (select 1 from public.courses c where c.id = course_id and c.user_id = (select auth.uid()))
    );

create policy "kendi kayıtları" on public.saved_items
    for all using ((select auth.uid()) = user_id)
    with check (
        (select auth.uid()) = user_id
        and exists (select 1 from public.courses c where c.id = course_id and c.user_id = (select auth.uid()))
    );

-- 4) Anlamsal arama ----------------------------------------------------------------
create or replace function public.match_chunks(
    p_course uuid,
    p_query  extensions.vector,
    p_k      integer default 6,
    p_files  text[] default null
)
returns table (id uuid, file text, page integer, content text, similarity double precision)
language sql
stable
security invoker
set search_path = public, extensions
as $$
    select c.id, c.file, c.page, c.content, 1 - (c.embedding <=> p_query) as similarity
    from public.chunks c
    where c.course_id = p_course
      and (p_files is null or c.file = any (p_files))
    order by c.embedding <=> p_query
    limit least(greatest(p_k, 1), 20);
$$;

-- 5) Kaynak listesi (dosya başına sayfa ve parça sayısı) ------------------------------
create or replace view public.course_sources
with (security_invoker = true) as
    select course_id, file, count(distinct page)::int as pages, count(*)::int as chunks,
           min(created_at) as added_at
    from public.chunks
    group by course_id, file;
