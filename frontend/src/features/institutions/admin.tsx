"use client";
import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/services/api";
import { Button } from "@/components/ui/button";
export function Administration({ platform = false }: { platform?: boolean }) {
  const [id, setId] = useState("");
  const client = useQueryClient();
  const memberships = useQuery({
    queryKey: ["memberships"],
    queryFn: () =>
      api<
        {
          institution_name?: string;
          institution_id: string;
          roles: string[];
          status: string;
        }[]
      >("/users/me/memberships"),
  });
  const rows = useQuery({
    queryKey: ["review", platform, id],
    enabled: platform || !!id,
    queryFn: () =>
      api<
        {
          id: string;
          status: string;
          user_id?: string;
          member_name?: string;
          institution_name?: string;
          editable?: boolean;
          roles?: string[];
          institution_id: string;
        }[]
      >(
        platform
          ? "/admin/verification-requests"
          : "/institutions/" + id + "/members",
      ),
  });
  const action = useMutation({
    mutationFn: ({ row, verb }: { row: string; verb: string }) =>
      api(
        (platform ? "/admin/verification-requests/" : "/memberships/") +
          row +
          "/" +
          verb,
        "POST",
      ),
    onSuccess: () => client.invalidateQueries({ queryKey: ["review"] }),
  });
  return (
    <>
      <h1>{platform ? "Institution verification" : "Membership approvals"}</h1>
      {!platform && (
        <label>
          Institution
          <select value={id} onChange={(e) => setId(e.target.value)}>
            <option value="">Select institution</option>
            {memberships.data
              ?.filter(
                (m) =>
                  m.status === "active" &&
                  m.roles.includes("institution_admin"),
              )
              .map((m) => (
                <option key={m.institution_id} value={m.institution_id}>
                  {m.institution_name || m.institution_id}
                </option>
              ))}
          </select>
        </label>
      )}
      {rows.error && <p role="alert">{rows.error.message}</p>}
      {rows.data?.length === 0 && <p>No requests.</p>}
      {rows.data?.map((r) => (
        <article key={r.id} data-user-id={r.user_id}>
          <p>
            {r.member_name ||
              r.institution_name ||
              r.user_id ||
              r.institution_id}
            : {r.status}
          </p>
          {r.editable && <RoleEditor id={r.id} roles={r.roles || []} />}
          {r.status === "pending" && (
            <div className="flex gap-3">
              <Button
                disabled={action.isPending}
                onClick={() => action.mutate({ row: r.id, verb: "approve" })}
              >
                Approve
              </Button>
              <Button
                variant="outline"
                disabled={action.isPending}
                onClick={() => action.mutate({ row: r.id, verb: "reject" })}
              >
                Reject
              </Button>
            </div>
          )}
        </article>
      ))}
      {action.error && <p role="alert">{action.error.message}</p>}
    </>
  );
}

function RoleEditor({ id, roles }: { id: string; roles: string[] }) {
  const client = useQueryClient();
  const change = useMutation({
    mutationFn: (values: FormDataEntryValue[]) =>
      api("/memberships/" + id + "/roles", "POST", { roles: values }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["review"] }),
  });
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        change.mutate(new FormData(e.currentTarget).getAll("role"));
      }}
    >
      <fieldset>
        <legend>Institution roles</legend>
        {[
          "student",
          "organizer",
          "faculty",
          "institution_admin",
          "volunteer",
        ].map((role) => (
          <label key={role} className="flex gap-2">
            <input
              className="w-auto"
              type="checkbox"
              name="role"
              value={role}
              defaultChecked={roles.includes(role)}
            />
            {role.replace("_", " ")}
          </label>
        ))}
      </fieldset>
      <Button disabled={change.isPending}>Update roles</Button>
      {change.error && <p role="alert">{change.error.message}</p>}
      {change.isSuccess && <p role="status">Roles updated</p>}
    </form>
  );
}
