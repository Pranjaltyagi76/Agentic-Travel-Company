import type { Metadata } from "next";
import Link from "next/link";

import styles from "./page.module.css";

export const metadata: Metadata = {
  title: "Privacy | AI Travel Company",
  description: "What AI Travel Company keeps about you, who it shares it with, and how to delete it.",
};

export default function Privacy() {
  return (
    <article className={styles.page}>
      <h1>Privacy</h1>
      <p className={styles.updated}>Last updated 1 January 2027</p>

      <h2>What we keep</h2>
      <ul>
        <li>
          When you sign in with Google: your name, email address and Google
          account id. We don’t get your password or anything else from your
          Google account.
        </li>
        <li>Your trip requests, with any dates, number of travellers and passport country you add, the plans we make for them and the changes you ask for.</li>
        <li>Trips you save, and whether you approved past plans, so later plans can suit you better.</li>
        <li>What you note as booked: the airline or hotel and what you paid. Only you can see it.</li>
        <li>Changes you make to a saved trip, and your packing list. Only you can see the packing list.</li>
        <li>If you go on a trip with a group: the name you choose for it, your votes, and the costs you share. Only the people in the group can see them.</li>
        <li>Photos you add to a trip, for you and its group. We keep a smaller copy without the place and time stored inside the photo.</li>
        <li>If you turn on trip reminders: the address your browser gives us for sending you notifications.</li>
        <li>How many trips and changes you’ve used today, for the daily limits.</li>
        <li>How often something goes wrong on the site, and how much AI is used. These are counts, without who or which trip.</li>
      </ul>

      <h2>Who else sees it</h2>
      <p>
        To make a plan, the details of your trip go to the services that do the
        work: Groq, and when it’s busy Cloudflare (the AI that writes the plan), Tavily (web search for
        flights, hotels and offers), Open-Meteo and OpenWeather (weather) and OpenStreetMap’s
        Nominatim (places on the map). We don’t send them your name or email.
        Links to Google Flights, Booking.com and Google Maps carry your
        places, and for bookings your dates and number of travellers, only when
        you open them. Reminders travel, encrypted, through the notification
        service of your browser’s maker, such as Google or Apple. The
        site runs on Vercel and the data is stored with Neon. We don’t sell
        your data or show ads.
      </p>

      <h2>Cookies</h2>
      <p>
        One cookie keeps you signed in, for up to 30 days. A second one lasts
        only while you sign in. There are no tracking or advertising cookies.
      </p>

      <h2>On your device</h2>
      <p>
        Your browser keeps a copy of the approved plans you open, with your
        bookings, packing list, group and photos, so they work without internet.
        Signing out removes what’s yours. On a shared computer, sign out when
        you’re done.
      </p>

      <h2>Shared links</h2>
      <p>
        When you share a saved trip, anyone with its link can see that trip
        plan and your changes to it. They can’t see your name, your email, what
        you’ve booked, your packing list, your photos or your other trips.
      </p>
      <p>
        An invite link is different: whoever opens it can sign in and join the
        trip’s group. People in a group see each other’s chosen names, votes,
        shared costs and photos, but not email addresses.
      </p>

      <h2>How long we keep it</h2>
      <p>
        Plans are deleted 30 days after you ask for them. Saved trips stay until
        you delete them. Daily usage counts and the record of what went wrong are deleted after 30 days.
      </p>

      <h2>Deleting your data</h2>
      <p>
        On <Link href="/account">your account</Link> page you can delete your
        account at any time. That deletes your plans, saved trips and the
        history we keep for you, and shared links stop working. In other people’s
        groups, costs you were part of stay so they can settle up, without your
        name. Your photos are deleted everywhere.
      </p>

      <h2>Questions</h2>
      <p>
        Ask on the project’s{" "}
        <a href="https://github.com/Pranjaltyagi76/Agentic-Travel-Company/issues">GitHub page</a>.
      </p>
    </article>
  );
}
