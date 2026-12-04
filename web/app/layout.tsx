import './globals.css';

export const metadata = {
  title: 'TUFELIA — Il tuo cielo personale',
  description: 'Astrologia personalizzata basata esclusivamente sul tuo tema natale. Oroscopo settimanale, consulti vocali e approfondimenti. Il tuo cielo, al singolare.',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="it">
      <body>{children}</body>
    </html>
  );
}
