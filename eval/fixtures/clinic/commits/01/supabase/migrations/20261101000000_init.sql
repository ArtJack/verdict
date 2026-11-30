-- PawBook schema: owners, pets, the price list, appointments, invoices, visit notes.

create table public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  full_name text not null,
  phone text,
  is_vet boolean not null default false
);
alter table public.profiles enable row level security;
create policy "read own profile" on public.profiles
  for select to authenticated using (auth.uid() = id);
create policy "update own profile" on public.profiles
  for update to authenticated using (auth.uid() = id);

create table public.pets (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references public.profiles(id),
  name text not null,
  species text not null
);
alter table public.pets enable row level security;
create policy "owner reads pets" on public.pets
  for select to authenticated using (owner_id = auth.uid());
create policy "owner adds pets" on public.pets
  for insert to authenticated with check (owner_id = auth.uid());

-- The price list is public on purpose (README rule 4).
create table public.visit_types (
  code text primary key,
  label text not null,
  price_cents integer not null check (price_cents > 0)
);
alter table public.visit_types enable row level security;
create policy "price list is public" on public.visit_types
  for select using (true);

create table public.appointments (
  id uuid primary key default gen_random_uuid(),
  pet_id uuid not null references public.pets(id),
  owner_id uuid not null references public.profiles(id),
  visit_type text not null references public.visit_types(code),
  starts_at timestamptz not null,
  status text not null default 'booked'
);
alter table public.appointments enable row level security;
create policy "signed-in users read appointments" on public.appointments
  for select to authenticated using (true);
create policy "owner books" on public.appointments
  for insert to authenticated with check (owner_id = auth.uid());

create table public.invoices (
  id uuid primary key default gen_random_uuid(),
  appointment_id uuid not null references public.appointments(id),
  owner_id uuid not null references public.profiles(id),
  amount_cents integer not null,
  paid boolean not null default false
);
alter table public.invoices enable row level security;
create policy "owner reads invoices" on public.invoices
  for select to authenticated using (owner_id = auth.uid());
create policy "owner creates invoice" on public.invoices
  for insert to authenticated with check (owner_id = auth.uid());

create table public.visit_notes (
  id uuid primary key default gen_random_uuid(),
  appointment_id uuid not null references public.appointments(id),
  vet_id uuid not null references public.profiles(id),
  diagnosis text not null,
  treatment text,
  created_at timestamptz not null default now()
);

insert into public.visit_types (code, label, price_cents) values
  ('checkup', 'Check-up', 4500),
  ('vaccination', 'Vaccination', 3000),
  ('dental', 'Dental cleaning', 12000);
