-- StudyPulse · 4. adım: çalışma yöntemleri (Cornell notu, zihin haritası)
-- saved_items.kind kısıtına iki yeni tür eklenir. Mevcut kayıtlar etkilenmez.
-- Supabase → SQL Editor'de bir kez çalıştırın.

alter table public.saved_items drop constraint if exists saved_items_kind_check;
alter table public.saved_items
    add constraint saved_items_kind_check
    check (kind in ('summary', 'quiz', 'flashcards', 'plan', 'chat', 'cornell', 'mindmap'));
