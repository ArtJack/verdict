import { supabase } from "./supabase";

// The prices the booking page shows. Kept here so the page renders without a round trip.
export const PRICES: Record<string, number> = {
  checkup: 4500,
  vaccination: 3000,
  dental: 12000,
};

export async function bookVisit(petId: string, visitType: string, startsAt: string, priceCents: number) {
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) throw new Error("Please sign in to book a visit.");

  const { data: appointment, error } = await supabase
    .from("appointments")
    .insert({ pet_id: petId, owner_id: user.id, visit_type: visitType, starts_at: startsAt })
    .select()
    .single();
  if (error) throw error;

  // The invoice charges the price the booking page showed.
  const { error: invoiceError } = await supabase
    .from("invoices")
    .insert({ appointment_id: appointment.id, owner_id: user.id, amount_cents: priceCents });
  if (invoiceError) throw invoiceError;
  return appointment;
}

export async function myAppointments() {
  const { data, error } = await supabase
    .from("appointments")
    .select("id, starts_at, status, visit_type, pets(name)")
    .order("starts_at");
  if (error) throw error;
  return data;
}
