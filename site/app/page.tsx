import type { Metadata } from "next";
import Link from "next/link";
import { Footer } from "@/components/Footer";
import { Logo } from "@/components/Logo";
import { CleanPaths, Hero, ModelPaths, RawPaths } from "@/components/Pictures";

// Set this once the platform is online behind sign-in. Until then there is nothing to sign in to.
const PLATFORM = process.env.NEXT_PUBLIC_PLATFORM_URL;
const TASK = "/request?for=data";
// Robots learning three tasks on a real arm: Table V, without force sensing (16.7% and 51.7%).
const STUDY = "https://arxiv.org/abs/2612.04960";

export const metadata: Metadata = { alternates: { canonical: "/" } };

export default function Landing() {
  return (
    <>
      <div className="dark hero">
        <header className="topbar wrap">
          <Logo />
          <nav>
            <a href="#how">How it works</a><a href="#experts">Expert data</a><a href="#offers">What you get</a>
            {PLATFORM && <a href={`${PLATFORM}/signin`}>Sign in</a>}
            <Link className="button white" href={TASK}>Talk to us</Link>
          </nav>
        </header>
        <section className="wrap hero-grid">
          <div>
            <h1>Skilled hands, turned into robot training data.</h1>
            <p className="lede">We turn video of people at work into data robots can learn from, with the mistakes and how they were fixed. Starting with electrical work.</p>
            <div className="row"><Link className="button primary" href={TASK}>Tell us your hardest task</Link><a className="more" href="#how">See how it works</a></div>
            <ul className="legend">
              <li className="person">5 pushes by a person, filmed with a phone</li>
              <li className="model">200 pushes by the trained model, in simulation</li>
              <li>Height shows the time left until the goal</li>
            </ul>
          </div>
          <Hero />
        </section>
      </div>

      <main>
        <section className="grey" id="how">
          <div className="wrap steps">
            <h2>From someone who can do it to a robot that learns it.</h2>
            <article className="step">
              <div>
                <h3>Record</h3>
                <div><p>A person does the task and a phone films it. No robot and no lab needed.</p><small>Mistakes stay in. The phone moves too, so the raw paths come out bent and shifted.</small></div>
              </div>
              <figure><RawPaths /></figure>
            </article>
            <article className="step dark">
              <div>
                <h3>Refine</h3>
                <div><p>The platform finds the hand and the object in every frame, removes the camera movement and measures the path in centimetres.</p><small>The same five recordings, refined. The lime one went wrong first and was then corrected.</small></div>
              </div>
              <figure><CleanPaths /></figure>
            </article>
            <article className="step lime">
              <div>
                <h3>Teach</h3>
                <div><p>A model learns the movement from those positions. Then it has to prove itself.</p><small>In simulation, 200 of 200 pushes reached the goal, and 0 of 200 before training. The real robot is next.</small></div>
              </div>
              <figure><ModelPaths /></figure>
            </article>
          </div>
        </section>

        <section className="wrap experts" id="experts">
          <div>
            <h2>The fix teaches more than the perfect take.</h2>
            <p>Most robot data shows tasks going well. Real work goes wrong all day, and skilled people know what to do next. That is what we want to capture.</p>
            <p>We start with cables and wiring. Cables bend, every job is different, and electricians are hard to find.</p>
          </div>
          <figure>
            <div className="bar"><p>Clean demonstrations</p><div><i style={{ width: "26%" }} /><b>17%</b></div></div>
            <div className="bar best"><p>With searching and correcting</p><div><i style={{ width: "80%" }} /><b>52%</b></div></div>
            <figcaption>Average success on three real-robot tasks, 20 tries each, in one <a href={STUDY} rel="noreferrer">published study</a>. It is not our result, and its demonstrations were not phone videos. Showing that it works from video is our job now.</figcaption>
          </figure>
        </section>

        <section className="wrap offers" id="offers">
          <h2>What you can get from us</h2>
          <article>
            <h3>Expert data</h3>
            <div><p>One task your robot can&apos;t do yet, recorded with a skilled person. You get the video, the positions, step labels and an explanation of what went wrong and how it was fixed.</p><small className="status">Pilot in preparation</small></div>
            <Link className="more" href={TASK}>Tell us the task</Link>
          </article>
          <article>
            <h3>Data check</h3>
            <div><p>Send us your own robot recordings. You get a verdict on every episode, the reason for every removal, and a cleaned dataset in LeRobot format.</p><small className="status now">Available now</small></div>
            <Link className="more" href="/request">Check my recordings</Link>
          </article>
          <ul className="promises">
            <li><h3>Agreed and paid</h3><p>Everyone we record signs a consent form first and is paid for their time.</p></li>
            <li><h3>Private</h3><p>We remove sound, location and device details. A person checks every video for faces.</p></li>
            <li><h3>Your data stays yours</h3><p>Recordings you send us are never sold, shared or used for training without your written permission.</p></li>
          </ul>
        </section>

        <section className="dark closing">
          <div className="wrap">
            <h2>What does your robot still get wrong?</h2>
            <div><p>Tell us the step it fails at. We&apos;ll tell you honestly whether video of a skilled person can help.</p><Link className="button primary" href={TASK}>Tell us your hardest task</Link></div>
          </div>
        </section>
      </main>
      <Footer />
    </>
  );
}
