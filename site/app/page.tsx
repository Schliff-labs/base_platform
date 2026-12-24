import type { Metadata } from "next";
import Link from "next/link";
import { Footer } from "@/components/Footer";
import { Inspection } from "@/components/Inspection";
import { Logo } from "@/components/Logo";
import { RECEIPT } from "@/lib/receipt";

// Set this once the platform is online behind sign-in. Until then there is nothing to sign in to.
const PLATFORM = process.env.NEXT_PUBLIC_PLATFORM_URL;

export const metadata: Metadata = { alternates: { canonical: "/" } };

const STEPS = [
  ["Inspect", "We read LeRobot v2.1 and v3.0. Motion, gripper, timing and video are measured in every episode, and each problem gets a name."],
  ["Separate", "Flagged episodes go to a person, who decides what stays. Every removal is listed with its reason."],
  ["Finish", "Pick-and-place episodes are labelled from reach to release. You get the dataset back in LeRobot format."],
  ["Prove", "One policy learns from the raw data, one from the refined data. Then both run on a real robot."],
];
const FLAGS = ["idle", "no_grasp", "failed_grasp", "not_released", "regrasp", "jerky", "blurry"];
const POLICIES = [
  ["raw", "Raw data", "Every recording, as it came in"],
  ["refined", "Refined by Schliff", "Flagged episodes removed after review"],
  ["random", "Random removal", "The same number of episodes, removed at random"],
] as const;

export default function Landing() {
  return (
    <>
      <header className="topbar"><div className="wrap">
        <Logo />
        <nav>
          <a href="#method">Method</a><a href="#receipt">Receipt</a><a href="#neutral">Why neutral</a>
          {PLATFORM && <a href={`${PLATFORM}/signin`}>Sign in</a>}
        </nav>
        <Link className="button primary small" href="/request">Request a data check</Link>
      </div></header>
      <main>
        <section className="wrap hero">
          <h1>Train only on <em>what works.</em></h1>
          <div>
            <p>Schliff Labs checks robot demonstrations before you train on them: which to keep, which to drop, and why. Independent, because we don&apos;t sell data.</p>
            <div className="row"><Link className="button primary" href="/request">Request a data check</Link><a className="button" href="#method">How it works</a></div>
          </div>
          <Inspection />
        </section>

        <section className="wrap problem">
          <div>
            <h2>More hours don&apos;t make better data.</h2>
            <p>Teleoperation sessions hold pauses, slipped grasps and attempts that never finish. A policy learns those too, and it often only shows after a training run that didn&apos;t work.</p>
          </div>
          <ul>
            <li>You record the demonstrations.</li>
            <li>We separate what helps from what hurts.</li>
            <li><em>The robot decides who was right.</em></li>
          </ul>
        </section>

        <section className="wrap method" id="method">
          <h2>From raw recording to a dataset you can trust.</h2>
          <ol>
            {STEPS.map(([title, text], i) => (
              <li key={title}>
                <h3>{title}</h3>
                <p>{text}</p>
                {i === 0 && <ul aria-label="Some of the problems we name">{FLAGS.map((flag) => <li key={flag}>{flag}</li>)}</ul>}
              </li>
            ))}
          </ol>
        </section>

        <section className="receipt" id="receipt">
          <div className="wrap">
            <div>
              <h2>Every claim ends on a robot.</h2>
              <p>{RECEIPT ? "We trained" : "We will train"} the same policy three times, with the same task, robot and settings, and count the successes. The third run is the control: it shows whether our checks picked the right episodes, or whether any cut would have helped.</p>
            </div>
            <div>
              <dl>
                {POLICIES.map(([key, name, text]) => (
                  <div key={key} className={key}>
                    <dt>{name}<small>{text}</small></dt>
                    <dd>{RECEIPT ? `${RECEIPT[key]} / ${RECEIPT.trials}` : "to be tested"}</dd>
                  </div>
                ))}
              </dl>
              <p>{RECEIPT
                ? `Successful trials. ${RECEIPT.policy}, task: ${RECEIPT.task}.`
                : "No robot trials yet. We are preparing the first test: at least 50 trials per policy, from five marked start positions, on an SO-101 arm. The result goes here, whatever it shows."}</p>
            </div>
          </div>
        </section>

        <section className="wrap neutral" id="neutral">
          <div>
            <h2>We don&apos;t sell data. We judge it.</h2>
            <p>A seller who checks their own data has a reason to like the answer. We own none of the datasets we check, so our verdict reads the same to the team that recorded the data and the team that buys it.</p>
          </div>
          <div>
            <article>
              <h3>Know before you train.</h3>
              <p>For robotics teams. Send one to two hours of raw demonstrations. You get a verdict on every episode and a curated dataset. Where we can reproduce the task on our arm, we can test it on the robot too.</p>
              <Link className="button primary" href="/request">Request a data check</Link>
            </article>
            <article>
              <h3>Ship with proof.</h3>
              <p>For data sellers. We are developing an independent check for delivered batches, so your buyers can see what was tested before they spend a training run on it. Help us shape it.</p>
              <Link className="button" href="/request?for=seller">Talk to us</Link>
            </article>
          </div>
        </section>

        <section className="wrap closing">
          <h2>Send us one hour of <em>raw data.</em></h2>
          <div>
            <p>In LeRobot v2.1 or v3.0. The first checks are free while we work with our first partners.</p>
            <Link className="button primary" href="/request">Request a data check</Link>
          </div>
        </section>
      </main>
      <Footer />
    </>
  );
}
