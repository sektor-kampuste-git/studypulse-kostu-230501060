-- StudyPulse şeması v3: sınav takvimi, ders programı, İngilizce serisi
-- Supabase SQL Editor'da bir kez çalıştırılır (v1 ve v2'den sonra).
--
--   * Bir derse birden çok sınav eklenebilir (vize, final, quiz, sunum).
--   * Ders programı kullanıcı tarafından girilir.
--   * Alev (seri) yalnızca İngilizce çalışmasındadır: günde bir kayıt.

-- 1) Ders artık tek bir sınava bağlı değil -------------------------------------------
alter table public.courses alter column exam_date drop not null;
alter table public.courses drop constraint if exists exam_after_start;

-- 2) Sınav takvimi ------------------------------------------------------------------
create table if not exists public.exams (
    id          uuid primary key default gen_random_uuid(),
    user_id     uuid not null default auth.uid() references auth.users (id) on delete cascade,
    course_id   uuid not null references public.courses (id) on delete cascade,
    kind        text not null check (kind in ('Vize', 'Final', 'Quiz', 'Sunum', 'Bütünleme', 'Diğer')),
    exam_date   date not null,
    created_at  timestamptz not null default now()
);
create index if not exists exams_user_date_idx on public.exams (user_id, exam_date);

-- 3) Ders programı ------------------------------------------------------------------
create table if not exists public.schedule_entries (
    id          uuid primary key default gen_random_uuid(),
    user_id     uuid not null default auth.uid() references auth.users (id) on delete cascade,
    course_id   uuid not null references public.courses (id) on delete cascade,
    weekday     smallint not null check (weekday between 0 and 6),  -- 0 = Pazartesi
    start_time  time not null,
    end_time    time not null,
    room        text not null default '' check (char_length(room) <= 40),
    constraint ends_after_start check (end_time > start_time)
);
create index if not exists schedule_user_day_idx on public.schedule_entries (user_id, weekday, start_time);

-- 4) İngilizce günlük sonuç (alev bunu okur) ------------------------------------------
create table if not exists public.english_results (
    user_id     uuid not null default auth.uid() references auth.users (id) on delete cascade,
    day         date not null default (now() at time zone 'Europe/Istanbul')::date,
    level       text not null check (level in ('A2', 'B1', 'B2', 'C1')),
    total       smallint not null check (total between 1 and 20),
    correct     smallint not null check (correct between 0 and total),
    created_at  timestamptz not null default now(),
    primary key (user_id, day)
);

-- 5) Satır Düzeyinde Güvenlik -------------------------------------------------------
alter table public.exams            enable row level security;
alter table public.schedule_entries enable row level security;
alter table public.english_results  enable row level security;

create policy "kendi sınavları" on public.exams
    for all using ((select auth.uid()) = user_id)
    with check (
        (select auth.uid()) = user_id
        and exists (select 1 from public.courses c where c.id = course_id and c.user_id = (select auth.uid()))
    );

create policy "kendi programı" on public.schedule_entries
    for all using ((select auth.uid()) = user_id)
    with check (
        (select auth.uid()) = user_id
        and exists (select 1 from public.courses c where c.id = course_id and c.user_id = (select auth.uid()))
    );

create policy "kendi İngilizce sonuçları" on public.english_results
    for all using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
