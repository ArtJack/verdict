import { useEffect, useState } from "react";
import { supabase } from "./supabase";

type Note = { id: string; diagnosis: string; treatment: string | null; created_at: string };

// Shown on the appointment page. Only vets get this panel.
export function VetNotes({ appointmentId, isVet }: { appointmentId: string; isVet: boolean }) {
  const [notes, setNotes] = useState<Note[]>([]);
  const [draft, setDraft] = useState("");

  useEffect(() => {
    supabase.from("visit_notes").select("*").eq("appointment_id", appointmentId)
      .then(({ data }) => setNotes(data ?? []));
  }, [appointmentId]);

  if (!isVet) return null;

  async function save() {
    const { data: { user } } = await supabase.auth.getUser();
    await supabase.from("visit_notes").insert({ appointment_id: appointmentId, vet_id: user!.id, diagnosis: draft });
    setDraft("");
  }

  return (
    <section>
      <h3>Visit notes</h3>
      {notes.map((n) => <p key={n.id}>{n.diagnosis} {n.treatment}</p>)}
      <textarea value={draft} onChange={(e) => setDraft(e.target.value)} />
      <button onClick={save}>Save note</button>
    </section>
  );
}
