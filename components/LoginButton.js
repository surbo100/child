import { signInWithGoogle, logout } from "../lib/auth";

export default function LoginButton({ user }) {
  return user ? (
    <button onClick={logout}>로그아웃</button>
  ) : (
    <button onClick={signInWithGoogle}>Google 로그인</button>
  );
}