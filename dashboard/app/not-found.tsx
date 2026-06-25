import { NotFoundView } from "@/components/not-found/not-found-view";
import { getCurrentUser } from "@/lib/session";

export default async function NotFound() {
  const user = await getCurrentUser();

  return <NotFoundView isAuthenticated={Boolean(user)} />;
}
