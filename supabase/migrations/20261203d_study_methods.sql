-- StudyPulse · 4. adım: çalışma yöntemleri ve sınav çözümleri
-- saved_items.kind kısıtına üç yeni tür eklenir:
--   cornell  · Cornell notu
--   mindmap  · zihin haritası
--   attempt  · çözülen sınavın sonucu (zayıf konu raporu bunlardan hesaplanır)
-- Mevcut kayıtlar etkilenmez. Supabase → SQL Editor'de bir kez çalıştırın.

alter table public.saved_items drop constraint if exists saved_items_kind_check;
alter table public.saved_items
    add constraint saved_items_kind_check
    check (kind in ('summary', 'quiz', 'flashcards', 'plan', 'chat', 'cornell', 'mindmap', 'attempt'));
