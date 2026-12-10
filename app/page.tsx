import {
  IconArrowRight,
  IconAvatar,
  IconCheck,
  IconClock,
  IconSend,
  IconShield,
  IconVideo,
} from "./components/icons";

const PLANS = [
  {
    name: "Starter",
    price: 29,
    blurb: "For getting your first month of content out.",
    features: [
      "5 videos a month",
      "Your AI avatar + voice clone",
      "Weekly content plan and scripts",
      "YouTube publishing",
      "You approve every script",
    ],
    featured: false,
  },
  {
    name: "Growth",
    price: 79,
    blurb: "For a steady presence on video and LinkedIn.",
    features: [
      "15 videos a month",
      "Everything in Starter",
      "LinkedIn post from every video",
      "Priority rendering",
      "You approve every script",
    ],
    featured: true,
  },
  {
    name: "Pro",
    price: 149,
    blurb: "For publishing everywhere, every week.",
    features: [
      "30 videos a month",
      "Everything in Growth",
      "Shorts and Reels from every video",
      "Captions burned into every video",
      "You approve every script",
    ],
    featured: false,
  },
];

export default function Home() {
  return (
    <>
      <div className="hero">
        <span className="eyebrow">
          <IconClock size={14} /> Two minutes of recording. A month of content.
        </span>
        <h1>
          Record once. <span>Your AI keeps posting.</span>
        </h1>
        <p>
          Record yourself for 2 minutes, right here in your browser. PBaaS creates your
          AI avatar and voice clone, plans your weekly content, writes the scripts, and
          publishes the videos — you only approve.
        </p>
        <div className="hero-ctas">
          <a className="btn" href="/avatar">
            Create your avatar <IconArrowRight size={17} />
          </a>
          <a className="btn secondary" href="#how">See how it works</a>
        </div>
        <div className="trust-row">
          <span><IconCheck size={15} /> No camera crew</span>
          <span><IconCheck size={15} /> No editing</span>
          <span><IconCheck size={15} /> Nothing posts without your approval</span>
          <span><IconCheck size={15} /> Everything happens on this site</span>
        </div>
      </div>

      <section className="block" id="how">
        <h2>How it works</h2>
        <p>Three steps, once. Then a new video every week, made by your avatar, approved by you.</p>
        <div className="cards">
          <div className="card">
            <span className="card-icon"><IconVideo size={22} /></span>
            <h3>1. Record 2 minutes</h3>
            <p>Your browser camera opens on this site — or upload a video, or a photo and a voice recording. Talk naturally; we give you a sample script if you want one.</p>
          </div>
          <div className="card">
            <span className="card-icon"><IconAvatar size={22} /></span>
            <h3>2. We build your avatar</h3>
            <p>Your AI twin and voice clone are created from that one recording. A short consent step keeps it safe and legal.</p>
          </div>
          <div className="card">
            <span className="card-icon"><IconSend size={22} /></span>
            <h3>3. Approve and publish</h3>
            <p>Each week you get scripts to approve. Approved scripts become videos and go out to YouTube and LinkedIn.</p>
          </div>
        </div>
      </section>

      <section className="block" id="pricing">
        <h2>Pricing</h2>
        <p>Simple monthly plans for founders, coaches and consultants. Cancel anytime.</p>
        <div className="cards">
          {PLANS.map((plan) => (
            <div key={plan.name} className={`card price-card${plan.featured ? " featured" : ""}`}>
              {plan.featured && <span className="badge">Most popular</span>}
              <h3 style={{ margin: 0 }}>{plan.name}</h3>
              <div className="price">${plan.price}</div>
              <div className="per">per month</div>
              <p style={{ marginTop: 10 }}>{plan.blurb}</p>
              <ul className="feat-list">
                {plan.features.map((f) => (
                  <li key={f}><IconCheck size={15} /> {f}</li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </section>

      <section className="block">
        <h2>Built for personal brands</h2>
        <p>
          PBaaS is for founders, coaches and consultants who know they should post every
          week but never find the time. You bring 2 minutes and your ideas. The system
          brings the camera, the studio and the editor.
        </p>
        <p style={{ marginTop: 18, display: "flex", gap: 10, alignItems: "center" }}>
          <a className="btn" href="/avatar">
            Start with your avatar <IconArrowRight size={17} />
          </a>
          <span className="small" style={{ display: "inline-flex", gap: 6, alignItems: "center" }}>
            <IconShield size={15} /> Your likeness is only ever used with your consent.
          </span>
        </p>
      </section>
    </>
  );
}
