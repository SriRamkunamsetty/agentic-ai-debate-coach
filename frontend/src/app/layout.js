import './globals.css';
import Navbar from '../components/Navbar';
import Footer from '../components/Footer';
import PageMotion from '../components/PageMotion';

export const metadata = {
  title: 'LOGOS.AI | Agentic AI Debate Coach & Presentation Analytics Platform',
  description: 'Detect fallacies in real-time. Simulate world-class opponents. Master the podium.',
  icons: {
    icon: '/logo.png',
    shortcut: '/logo.png',
    apple: '/logo.png',
  },
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>
        <Navbar />
        <main>
          <PageMotion>{children}</PageMotion>
        </main>
        <Footer />
      </body>
    </html>
  );
}
