import { type FormEvent, useState } from "react";
import { api } from "./api";
import { ThemeToggle } from "./theme";
import type { Member } from "./types";

interface Props {
  mode: "login" | "register";
  onDone: (member: Member) => void;
}

/** The login and sign-up screens. */
export function Auth({ mode, onDone }: Props) {
  const signingUp = mode === "register";
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  function submit(event: FormEvent): void {
    event.preventDefault();
    setError("");
    setBusy(true);
    const done = signingUp ? api.register(name, email, password) : api.login(email, password);
    done.then(onDone).catch((err: unknown) => {
      setError(err instanceof Error ? err.message : String(err));
      setBusy(false);
    });
  }

  return (
    <main className="auth" data-screen={mode}>
      <ThemeToggle className="auth-theme" />
      <h1>Taskboard</h1>
      <h2>{signingUp ? "Create your account" : "Log in"}</h2>
      <form className="auth-form" onSubmit={submit}>
        {signingUp && (
          <>
            <label htmlFor="name">Name</label>
            <input
              id="name"
              required
              maxLength={80}
              autoComplete="name"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </>
        )}
        <label htmlFor="email">Email</label>
        <input
          id="email"
          type="email"
          required
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <label htmlFor="password">Password</label>
        <input
          id="password"
          type="password"
          required
          minLength={signingUp ? 8 : 1}
          autoComplete={signingUp ? "new-password" : "current-password"}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        {signingUp && <p className="hint">At least 8 characters.</p>}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <button type="submit" className="primary" disabled={busy}>
          {signingUp ? "Create account" : "Log in"}
        </button>
      </form>
      <p className="switch">
        {signingUp ? "Already have an account? " : "New here? "}
        <a href={signingUp ? "#/login" : "#/register"}>{signingUp ? "Log in" : "Create an account"}</a>
      </p>
    </main>
  );
}
