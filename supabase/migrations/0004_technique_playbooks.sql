-- 
-- HỒ SƠ 5 MẮT XÍCH CHUYÊN SÂU (0004_technique_playbooks.sql)
-- 

CREATE TABLE IF NOT EXISTS public.technique_playbooks (
    attack_id TEXT PRIMARY KEY,
    technique_name TEXT NOT NULL,
    summary_vi TEXT NOT NULL,
    review_status TEXT NOT NULL DEFAULT 'draft' CHECK (review_status IN ('draft', 'reviewed')),
    behavior JSONB NOT NULL,
    artifacts JSONB NOT NULL,
    telemetry JSONB NOT NULL,
    detection JSONB NOT NULL,
    mitigation JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE public.technique_playbooks ENABLE ROW LEVEL SECURITY;

DO $$
BEGIN
    DROP POLICY IF EXISTS p_select_playbooks ON public.technique_playbooks;
    CREATE POLICY p_select_playbooks ON public.technique_playbooks FOR SELECT TO authenticated USING (true);
EXCEPTION WHEN OTHERS THEN
    NULL;
END $$;
