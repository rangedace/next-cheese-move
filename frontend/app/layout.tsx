import "./studio.css";
export const metadata = {
  title: "ChessVision · Atelier d’analyse",
  description: "Analyse privée de positions d’échecs avec Stockfish",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fr">
      <body>{children}</body>
    </html>
  );
}
