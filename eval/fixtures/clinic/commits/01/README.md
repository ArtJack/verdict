# PawBook

Online booking for a small vet clinic. Pet owners sign up, add their pets and book a
visit; the clinic's vets write notes on each visit. A Vite + React app on Supabase: the
browser talks to the database directly, with the project's anon key.

## Rules

1. A pet owner sees only their own pets, appointments and invoices.
2. Visit notes hold a pet's diagnosis and treatment. Only the clinic's vets and the pet's
   owner may read them, and only vets may write them.
3. The clinic sets the price of each kind of visit (`visit_types`). An invoice always
   charges that price, whatever the booking page shows.
4. The price list itself is public, so people can see prices before they sign up.
5. Vet accounts are made by the clinic manager in the Supabase dashboard (`is_vet`).

## Run it

    npm install
    cp .env.example .env    # VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY
    npm run dev

The schema is in `supabase/migrations/`.
