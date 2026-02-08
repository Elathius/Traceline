import { useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';

export default function HomePage() {
  const navigate = useNavigate();

  return (
    <div className="relative h-screen w-full overflow-hidden bg-black">
      {/* Background image */}
      <img
        src="/Tracehomepage.png"
        alt="Traceline"
        className="absolute inset-0 w-full h-full object-cover"
      />

      {/* Neon yellow diagonal glow — bottom-left corner */}
      <div
        className="absolute bottom-0 left-0 w-[70%] h-[70%] pointer-events-none"
        style={{
          background: 'radial-gradient(ellipse at 0% 100%, rgba(220, 180, 0, 0.35) 0%, rgba(200, 160, 0, 0.15) 30%, transparent 65%)',
        }}
      />

      {/* Subtle bottom fade */}
      <div className="absolute inset-0 bg-gradient-to-t from-black/40 via-transparent to-transparent" />

      {/* Content */}
      <div
  style={{
    position: "relative",
    height: "100vh",
    width: "100vw",
  }}
>
  <button
    onClick={() => navigate('/upload')}
    role="button"
    style={{
      /* positioning */
      position: "absolute",
      left: "46%",
      bottom: "30%",
      transform: "translateX(-50%)",

      /* button-17 styles */
      alignItems: "center",
      appearance: "none",
      backgroundColor: "#fff",
      borderRadius: "24px",
      border: "none",
      boxShadow:
        "rgba(60, 64, 67, 0.3) 0 1px 3px 0, rgba(60, 64, 67, 0.15) 0 4px 8px 3px",
      boxSizing: "border-box",
      color: "#3c4043",
      cursor: "pointer",
      display: "inline-flex",
      fill: "currentColor",
      fontFamily: `"Google Sans", Roboto, Arial, sans-serif`,
      fontSize: "14px",
      fontWeight: 500,
      height: "48px",
      justifyContent: "center",
      letterSpacing: "0.25px",
      lineHeight: "normal",
      maxWidth: "100%",
      overflow: "visible",
      padding: "2px 24px",
      position: "absolute",
      textAlign: "center",
      textTransform: "none",
      transition:
        "box-shadow 280ms cubic-bezier(.4, 0, .2, 1), opacity 15ms linear 30ms, transform 270ms cubic-bezier(0, 0, .2, 1)",
      userSelect: "none",
      WebkitUserSelect: "none",
      touchAction: "manipulation",
      width: "auto",
      willChange: "transform, opacity",
      zIndex: 0,
    }}
  >
    Begin
  </button>
</div>

    </div>
  );
}
