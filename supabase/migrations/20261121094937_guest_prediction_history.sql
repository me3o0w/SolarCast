begin;

create table public.solarcast_guest_predictions (
    id bigint generated always as identity primary key,
    browser_key text not null check (browser_key ~ '^[0-9a-f]{64}$'),
    snapshot_key text not null,
    source text not null check (source in ('Overview', 'Manual prediction')),
    predicted_for timestamptz not null,
    saved_at timestamptz not null default now(),
    sunlight double precision not null check (sunlight >= 0 and sunlight < 'Infinity'::float8),
    air_temperature double precision not null check (abs(air_temperature) < 'Infinity'::float8),
    panel_temperature double precision not null check (abs(panel_temperature) < 'Infinity'::float8),
    predicted_power double precision not null check (predicted_power >= 0 and predicted_power < 'Infinity'::float8),
    unique (browser_key, snapshot_key)
);

create index solarcast_guest_predictions_history_idx
    on public.solarcast_guest_predictions (browser_key, saved_at desc, id desc);

alter table public.solarcast_guest_predictions enable row level security;
revoke all on public.solarcast_guest_predictions from public, anon, authenticated, service_role;
revoke all on sequence public.solarcast_guest_predictions_id_seq from public, anon, authenticated, service_role;
grant select, insert on public.solarcast_guest_predictions to service_role;
grant usage on sequence public.solarcast_guest_predictions_id_seq to service_role;

commit;
