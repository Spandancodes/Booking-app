"use client";
import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { api } from "@/services/api";
import { Button } from "@/components/ui/button";
const schema = z.object({
  education_level: z.string().min(1),
  student_number: z.string().max(80),
  grade: z.string().max(80),
  section: z.string().max(80),
  department: z.string().max(120),
  course: z.string().max(120),
  academic_year: z.string().max(30),
});
type Values = z.infer<typeof schema>;
export function Institutions() {
  const [q, setQ] = useState("");
  const [selected, setSelected] = useState("");
  const client = useQueryClient();
  const rows = useQuery({
    queryKey: ["institutions", q],
    queryFn: () =>
      api<{ id: string; name: string; institution_type: string }[]>(
        "/institutions?q=" + encodeURIComponent(q),
      ),
  });
  const memberships = useQuery({
    queryKey: ["memberships"],
    queryFn: () =>
      api<
        {
          id: string;
          institution_id: string;
          institution_name: string;
          status: string;
          roles: string[];
        }[]
      >("/users/me/memberships"),
  });
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<Values>({ resolver: zodResolver(schema) });
  const join = useMutation({
    mutationFn: (v: Values) =>
      api("/institutions/" + selected + "/join", "POST", v),
    onSuccess: () => client.invalidateQueries({ queryKey: ["memberships"] }),
  });
  return (
    <>
      <h1>Institution membership</h1>
      <label>
        Search institutions
        <input value={q} onChange={(e) => setQ(e.target.value)} />
      </label>
      {rows.isPending && <p>Searching…</p>}
      {rows.error && <p role="alert">{rows.error.message}</p>}
      {rows.data?.length === 0 && <p>No institutions found.</p>}
      {rows.data?.map((r) => (
        <article key={r.id}>
          <h2>{r.name}</h2>
          <p>{r.institution_type}</p>
          <Button variant="outline" onClick={() => setSelected(r.id)}>
            Select {r.name}
          </Button>
        </article>
      ))}
      {selected && (
        <form onSubmit={handleSubmit((v) => join.mutate(v))}>
          <h2>Academic details</h2>
          {Object.keys(schema.shape).map((k) => (
            <label key={k}>
              {k.replaceAll("_", " ")}
              <input {...register(k as keyof Values)} />
              {errors[k as keyof Values] && (
                <span role="alert">Check this field</span>
              )}
            </label>
          ))}
          <Button disabled={join.isPending}>Request membership</Button>
        </form>
      )}
      {join.error && <p role="alert">{join.error.message}</p>}
      {join.isSuccess && <p role="status">Request submitted</p>}
      <h2>Your memberships</h2>
      {memberships.data?.length === 0 && <p>No memberships yet.</p>}
      {memberships.data?.map((m) => (
        <article key={m.id}>
          <p>
            {m.institution_name || m.institution_id}: {m.status}
          </p>
          <p>Roles: {m.roles.join(", ")}</p>
        </article>
      ))}
    </>
  );
}
