export default function Home() {
  return (
    <>
      <div className="hero">
        <h1>Record once. <span>Your AI keeps posting.</span></h1>
        <p>
          Record yourself for 2 minutes, right here in your browser. PBaaS creates your
          AI avatar and voice clone, plans your weekly content, writes the scripts, and
          publishes the videos — you only approve.
        </p>
        <a className="btn" href="/avatar">Create your avatar</a>
        <p className="small" style={{ marginTop: 14 }}>
          No camera crew. No editing. No other website to visit — everything happens here.
        </p>
      </div>

      <section className="block" id="how">
        <h2>How it works</h2>
        <p>Three steps, once. Then a new video every week, made by your avatar, approved by you.</p>
        <div className="cards">
          <div className="card">
            <span className="step-num">1</span>
            <h3>Record 2 minutes</h3>
            <p>Your browser camera opens on this site. Talk naturally — we give you a sample script to read if you want one.</p>
          </div>
          <div className="card">
            <span className="step-num">2</span>
            <h3>We build your avatar</h3>
            <p>Your AI twin and voice clone are created from that one recording. A short consent recording keeps it safe and legal.</p>
          </div>
          <div className="card">
            <span className="step-num">3</span>
            <h3>Approve &amp; publish</h3>
            <p>Each week you get scripts to approve. Approved scripts become videos and go out to YouTube and LinkedIn.</p>
          </div>
        </div>
      </section>

      <section className="block" id="pricing">
        <h2>Pricing</h2>
        <p>Simple monthly plans for founders, coaches and consultants. Cancel anytime.</p>
        <div className="cards">
          <div className="card">
            <h3>Starter</h3>
            <div className="price">$29</div>
            <div className="per">per month</div>
            <p style={{ marginTop: 10 }}>5 videos a month, your avatar + voice clone, YouTube publishing.</p>
          </div>
          <div className="card">
            <h3>Growth</h3>
            <div className="price">$79</div>
            <div className="per">per month</div>
            <p style={{ marginTop: 10 }}>15 videos a month, LinkedIn posts from every video, priority rendering.</p>
          </div>
          <div className="card">
            <h3>Pro</h3>
            <div className="price">$149</div>
            <div className="per">per month</div>
            <p style={{ marginTop: 10 }}>30 videos a month, Shorts &amp; Reels repurposing, everything in Growth.</p>
          </div>
        </div>
      </section>

      <section className="block">
        <h2>Built for personal brands</h2>
        <p>
          PBaaS is for founders, coaches and consultants who know they should post every
          week but never find the time. You bring 2 minutes and your ideas. The system
          brings the camera, the studio and the editor.
        </p>
        <p style={{ marginTop: 18 }}>
          <a className="btn" href="/avatar">Start with your avatar</a>
        </p>
      </section>
    </>
  );
}
