import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import { Footer } from "@/components/Footer";
import { Logo } from "@/components/Logo";
import hero from "@/pictures/hero.webp";
import record from "@/pictures/record.webp";
import refine from "@/pictures/refine.webp";
import teach from "@/pictures/teach.webp";

// Set this once the platform is online behind sign-in. Until then there is nothing to sign in to.
const PLATFORM = process.env.NEXT_PUBLIC_PLATFORM_URL;
const PANEL = "(max-width: 900px) 100vw, 60vw";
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
        <section className="wrap hero-text">
          <h1>Building the data layer for robotics.</h1>
          <div>
            <p className="lede">We turn egocentric video of skilled work into training data for robots, including the mistakes and how they were fixed. Starting with electrical work.</p>
            <div className="row"><Link className="button primary" href={TASK}>Tell us your hardest task</Link><a className="more" href="#how">See how it works</a></div>
          </div>
        </section>
        <Image className="hero-picture" src={hero} alt="Loose strands on the left run together into one ordered bundle" sizes="(max-width: 900px) 200vw, 100vw" preload />
      </div>

      <main>
        <section className="grey" id="how">
          <div className="wrap steps">
            <h2>From someone who can do it to a robot that learns it.</h2>
            <article className="step">
              <div>
                <h3>Record</h3>
                <div><p>A person does the task and films it from their own point of view, with a phone. No robot and no lab needed.</p><small>Mistakes stay in, because the fix is what a robot rarely gets to see.</small></div>
              </div>
              <Image src={record} alt="Loose strands, each going its own way" sizes={PANEL} />
            </article>
            <article className="step dark">
              <div>
                <h3>Refine</h3>
                <div><p>The platform finds the hand and the object in every frame, removes the camera movement and measures the path in centimetres.</p><small>A person checks every recording before it is used.</small></div>
              </div>
              <Image src={refine} alt="The strands run through a steel ring and come out in order" sizes={PANEL} />
            </article>
            <article className="step lime">
              <div>
                <h3>Teach</h3>
                <div><p>A model learns the movement from those positions. Then it has to prove itself.</p><small>Our first test used five phone videos of one push. In simulation the model reached the goal 200 times out of 200, against 0 before training. The real robot is next.</small></div>
              </div>
              <Image src={teach} alt="The strands wound into one closed ring" sizes={PANEL} />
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
