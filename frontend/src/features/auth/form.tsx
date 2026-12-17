"use client";
import { useEffect, useSyncExternalStore } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { api } from "@/services/api";
import { Button } from "@/components/ui/button";
const password = z
  .string()
  .min(12, "Use at least 12 characters")
  .max(128, "Use at most 128 characters")
  .regex(/[a-zA-Z]/, "Include a letter")
  .regex(/[0-9]/, "Include a number");
const schemas = {
  login: z.object({ email: z.email(), password: z.string().min(1) }),
  register: z.object({
    first_name: z.string().min(1),
    last_name: z.string().min(1),
    email: z.email(),
    password,
  }),
  "forgot-password": z.object({ email: z.email() }),
  "reset-password": z.object({ password }),
  "verify-email": z.object({ token: z.string().min(20) }),
};
function subscribeLink(fn: () => void) {
  window.addEventListener("hashchange", fn);
  return () => window.removeEventListener("hashchange", fn);
}
function hasLink() {
  return !!new URLSearchParams(window.location.hash.slice(1)).get("token");
}
type Mode = keyof typeof schemas;
export function AuthForm({ mode }: { mode: Mode }) {
  const linked = useSyncExternalStore(subscribeLink, hasLink, () => false);
  const router = useRouter();
  const client = useQueryClient();
  const schema = schemas[mode];
  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors },
  } = useForm<Record<string, string>>({
    resolver: zodResolver(schema) as never,
  });
  useEffect(() => {
    if (mode === "verify-email") {
      const value =
        new URLSearchParams(window.location.hash.slice(1)).get("token") || "";
      setValue("token", value);
    }
  }, [mode, setValue, linked]);
  const mutation = useMutation({
    mutationFn: async (values: Record<string, string>) => {
      if (mode === "reset-password" || mode === "verify-email")
        values.token =
          values.token ||
          new URLSearchParams(window.location.hash.slice(1)).get("token") ||
          "";
      return api<{ message: string }>("/auth/" + mode, "POST", values);
    },
    onSuccess: () => {
      if (mode === "login") {
        client.clear();
        router.push("/onboarding");
      }
    },
  });
  const fields =
    mode === "register"
      ? ["first_name", "last_name", "email", "password"]
      : mode === "login"
        ? ["email", "password"]
        : mode === "forgot-password"
          ? ["email"]
          : mode === "reset-password"
            ? ["password"]
            : ["token"];
  return (
    <>
      <h1>{mode.replaceAll("-", " ")}</h1>
      <form onSubmit={handleSubmit((v) => mutation.mutate(v))}>
        {fields.map((name) =>
          linked && name === "token" ? (
            <input key={name} type="hidden" {...register(name)} />
          ) : (
            <label key={name}>
              {name.replaceAll("_", " ")}
              <input
                {...register(name)}
                type={
                  name === "password"
                    ? "password"
                    : name === "email"
                      ? "email"
                      : "text"
                }
                autoComplete={
                  name === "password"
                    ? mode === "login"
                      ? "current-password"
                      : "new-password"
                    : name === "email"
                      ? "email"
                      : "off"
                }
              />
              {errors[name] && (
                <span role="alert">{String(errors[name]?.message)}</span>
              )}
            </label>
          ),
        )}
        <Button disabled={mutation.isPending}>
          {mutation.isPending ? "Please wait…" : "Continue"}
        </Button>
      </form>
      {mutation.error && <p role="alert">{mutation.error.message}</p>}
      {mutation.data && <p role="status">{mutation.data.message}</p>}
      {mode === "login" && (
        <p className="mt-4">
          <a href="/api/v1/auth/google">
            Continue with Google (requires configuration)
          </a>
        </p>
      )}
      <p className="mt-4 flex gap-4">
        <Link href="/login">Sign in</Link>
        <Link href="/register">Register</Link>
        <Link href="/forgot-password">Forgot password</Link>
      </p>
    </>
  );
}
