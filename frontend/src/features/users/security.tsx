"use client";
import { useRouter } from "next/navigation";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { api } from "@/services/api";
import { Button } from "@/components/ui/button";
const schema = z.object({
  current_password: z.string().min(1),
  password: z
    .string()
    .min(12)
    .max(128)
    .regex(/[0-9]/)
    .regex(/[a-zA-Z]/),
});
export function Security() {
  const router = useRouter();
  const client = useQueryClient();
  const sessions = useQuery({
    queryKey: ["sessions"],
    queryFn: () =>
      api<{ id: string; current: boolean; created_at: string }[]>(
        "/users/me/sessions",
      ),
  });
  const action = useMutation({
    mutationFn: ({
      path,
      method,
      body,
    }: {
      path: string;
      method: string;
      body?: unknown;
    }) => api(path, method, body),
    onSuccess: (_, variables) => {
      if (variables.path.includes("/sessions/")) {
        void client.invalidateQueries();
      } else {
        client.clear();
        router.replace("/login");
      }
    },
  });
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<z.infer<typeof schema>>({ resolver: zodResolver(schema) });
  return (
    <>
      <h1>Account security</h1>
      <form
        onSubmit={handleSubmit((body) =>
          action.mutate({
            path: "/users/me/change-password",
            method: "POST",
            body,
          }),
        )}
      >
        <label>
          Current password
          <input type="password" {...register("current_password")} />
        </label>
        <label>
          New password (12+ characters, letters and numbers)
          <input type="password" {...register("password")} />
        </label>
        {errors.password && (
          <p role="alert">
            Use 12–128 characters including letters and numbers.
          </p>
        )}
        <Button>Change password</Button>
      </form>
      <h2>Sessions</h2>
      {sessions.data?.map((s) => (
        <article key={s.id} aria-label={`Session ${s.id}`}>
          {s.current && <strong>This device · </strong>}
          {s.created_at}{" "}
          <Button
            onClick={() =>
              action.mutate({
                path: "/users/me/sessions/" + s.id,
                method: "DELETE",
              })
            }
          >
            Revoke session
          </Button>
        </article>
      ))}
      <Button
        onClick={() => action.mutate({ path: "/auth/logout", method: "POST" })}
      >
        Log out
      </Button>{" "}
      <Button
        onClick={() => {
          if (window.confirm("Deactivate your account?"))
            action.mutate({ path: "/users/me/deactivate", method: "POST" });
        }}
      >
        Deactivate account
      </Button>
      {action.error && <p role="alert">{action.error.message}</p>}
      {action.isSuccess && <p role="status">Action completed</p>}
    </>
  );
}
