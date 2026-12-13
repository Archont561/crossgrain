import Image from 'next/image';
import Link from 'next/link';
import { ArrowDownRight, ArrowRight, Boxes, GitBranch, Layers2, MoveUpRight, Terminal, Workflow } from 'lucide-react';

const features = [
  { number: '01', icon: Boxes, title: 'Know your workspace', body: 'Give every project a place in the graph. Keep ownership and relationships explicit, across languages.' },
  { number: '02', icon: Workflow, title: 'Run things in order', body: 'Describe prerequisites once. Crossgrain plans the work, deduplicates it, and runs independent tasks in parallel.' },
  { number: '03', icon: GitBranch, title: 'Focus on what changed', body: 'Use declared inputs and project relationships to understand the work affected by a change.' },
];

export default function Home() {
  return <main className="home">
    <div className="home-shell">
      <header className="home-nav">
        <Link className="home-logo" href="/" aria-label="Crossgrain home"><Image src="/crossgrain-logo.svg" alt="Crossgrain" width={194} height={46} priority /></Link>
        <nav aria-label="Main navigation"><Link className="nav-link" href="/docs">Documentation</Link><Link className="nav-link nav-concepts" href="/docs/explanation/workspace-model">Concepts</Link><Link className="nav-button" href="/docs/tutorials/first-workspace">Get started <ArrowRight size={15}/></Link></nav>
      </header>
      <section className="hero">
        <div className="hero-copy">
          <div className="eyebrow"><span className="status-dot"/> A LITTLE MORE STRUCTURE, A LOT LESS FRICTION</div>
          <h1>Good work<br/>flows <em>together.</em></h1>
          <p className="hero-desc">One workspace. Many projects. Crossgrain brings your tasks and their relationships together, so you can focus on making things.</p>
          <div className="hero-actions"><Link className="primary-button" href="/docs/tutorials/first-workspace">Try the tutorial <ArrowRight size={17}/></Link><Link className="secondary-button" href="/docs">Explore the docs <ArrowDownRight size={17}/></Link></div>
          <p className="hero-note"><span>✳</span> An independent task-runner prototype</p>
        </div>
        <div className="hero-visual" aria-label="An example Crossgrain task plan">
          <div className="visual-accent accent-one"/><div className="visual-accent accent-two"/>
          <div className="terminal-card">
            <div className="terminal-top"><div className="terminal-dots"><i/><i/><i/></div><span>YOUR WORKSPACE</span><Terminal size={15}/></div>
            <div className="terminal-body"><div className="terminal-path">~/my-workspace <span>✳</span></div><div className="terminal-command"><span>$</span> crossgrain plan app:build</div><div className="terminal-rule"/><div className="tree-row"><span className="tree-bullet">●</span><strong>core:build</strong><span className="tree-label">prerequisite</span></div><div className="tree-line"/><div className="tree-row"><span className="tree-bullet active">●</span><strong>app:build</strong><span className="tree-label selected">selected</span></div><div className="terminal-success"><span>↳</span> Ready when you are.</div></div>
          </div>
          <div className="visual-stamp"><span>MADE FOR</span><strong>the in-between</strong><span>PROJECTS · TASKS · TOOLS</span></div>
          <div className="visual-index">FIG. 01 / THE WORKSPACE GRAPH</div>
        </div>
      </section>
      <div className="section-divider"><span>ONE THOUGHTFUL LAYER</span><span>BUILT FOR HOW PROJECTS CONNECT</span></div>
      <section className="features-section"><div className="features-intro"><div><div className="section-kicker">A BETTER KIND OF TOGETHER</div><h2>Keep the tools.<br/><em>Connect the dots.</em></h2></div><p>Your projects already have the tools they need. Crossgrain simply helps them work as one.</p></div>
        <div className="feature-grid">{features.map(({ number, icon: Icon, title, body }) => <article className="feature" key={number}><div className="feature-top"><span className="feature-icon"><Icon size={21} strokeWidth={1.6}/></span><span className="feature-number">{number} / 03</span></div><h3>{title}</h3><p>{body}</p></article>)}</div>
      </section>
      <section className="start-strip"><div className="start-icon"><Layers2 size={22}/></div><div><span className="section-kicker">START SMALL</span><h2>Ready to see how it fits?</h2><p>Explore the workspace model and build your first task graph.</p></div><Link href="/docs/tutorials/first-workspace" className="start-link">Try the tutorial <MoveUpRight size={17}/></Link></section>
      <footer className="home-footer"><span><strong>crossgrain.</strong> &nbsp; An independent workspace task runner.</span><span>EXPERIMENTAL SOFTWARE <span className="footer-dot">●</span> BUILT TO CONNECT</span></footer>
    </div>
  </main>;
}
