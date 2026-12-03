-- StudyPulse veritabanı şeması (v1)
-- Supabase SQL Editor'da bir kez çalıştırılır.
--
-- İlkeler
--   * PDF'in kendisi saklanmaz; yalnızca ondan üretilen sorular ve sonuçlar saklanır.
--   * Her tabloda user_id vardır ve Satır Düzeyinde Güvenlik (RLS) açıktır:
--     bir kullanıcı yalnızca kendi satırlarını görebilir ve değiştirebilir.
--   * Gün hesabı Türkiye saatine göre yapılır (alev gece yarısı İstanbul saatiyle döner).

-- 1) Dersler ve sınav takvimi ------------------------------------------------
create table if not exists public.courses (
    id            uuid primary key default gen_random_uuid(),
    user_id       uuid not null default auth.uid() references auth.users (id) on delete cascade,
    name          text not null check (char_length(name) between 1 and 80),
    exam_date     date not null,
    streak_start  date not null default (now() at time zone 'Europe/Istanbul')::date,
    created_at    timestamptz not null default now(),
    constraint exam_after_start check (exam_date >= streak_start)
);

-- 2) Soru bankası (PDF'ten bir kez üretilir) ----------------------------------
create table if not exists public.questions (
    id             uuid primary key default gen_random_uuid(),
    user_id        uuid not null default auth.uid() references auth.users (id) on delete cascade,
    course_id      uuid not null references public.courses (id) on delete cascade,
    question       text not null check (char_length(question) >= 10),
    options        jsonb not null check (jsonb_typeof(options) = 'array' and jsonb_array_length(options) = 4),
    correct_index  smallint not null check (correct_index between 0 and 3),
    explanation    text not null,
    source_file    text not null,
    source_page    integer not null check (source_page >= 1),
    created_at     timestamptz not null default now()
);
create index if not exists questions_course_idx on public.questions (course_id);

-- 3) Cevaplar (yanlış soruları tekrar sormak için) ---------------------------
create table if not exists public.attempts (
    id            uuid primary key default gen_random_uuid(),
    user_id       uuid not null default auth.uid() references auth.users (id) on delete cascade,
    course_id     uuid not null references public.courses (id) on delete cascade,
    question_id   uuid not null references public.questions (id) on delete cascade,
    answered_on   date not null default (now() at time zone 'Europe/Istanbul')::date,
    chosen_index  smallint not null check (chosen_index between 0 and 3),
    is_correct    boolean not null,
    created_at    timestamptz not null default now()
);
create index if not exists attempts_course_day_idx on public.attempts (course_id, answered_on);

-- 4) Günlük sonuç (alev bunu okur: o gün test bitti mi?) ----------------------
create table if not exists public.daily_results (
    user_id      uuid not null default auth.uid() references auth.users (id) on delete cascade,
    course_id    uuid not null references public.courses (id) on delete cascade,
    day          date not null default (now() at time zone 'Europe/Istanbul')::date,
    total        smallint not null check (total between 1 and 50),
    correct      smallint not null check (correct between 0 and total),
    created_at   timestamptz not null default now(),
    primary key (course_id, day)
);

-- Satır Düzeyinde Güvenlik -----------------------------------------------------
alter table public.courses       enable row level security;
alter table public.questions     enable row level security;
alter table public.attempts      enable row level security;
alter table public.daily_results enable row level security;

create policy "kendi dersleri" on public.courses
    for all using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

-- Soru, cevap ve sonuç eklerken dersin de aynı kullanıcıya ait olması zorunludur.
create policy "kendi soruları" on public.questions
    for all using ((select auth.uid()) = user_id)
    with check (
        (select auth.uid()) = user_id
        and exists (select 1 from public.courses c where c.id = course_id and c.user_id = (select auth.uid()))
    );

create policy "kendi cevapları" on public.attempts
    for all using ((select auth.uid()) = user_id)
    with check (
        (select auth.uid()) = user_id
        and exists (select 1 from public.courses c where c.id = course_id and c.user_id = (select auth.uid()))
    );

create policy "kendi günlük sonuçları" on public.daily_results
    for all using ((select auth.uid()) = user_id)
    with check (
        (select auth.uid()) = user_id
        and exists (select 1 from public.courses c where c.id = course_id and c.user_id = (select auth.uid()))
    );
