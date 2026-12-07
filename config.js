/* Market Lab website settings.

   coachUrl: the address of your Coach server (see coach-server/README.md), for example
     "https://market-lab-coach.your-name.workers.dev". Leave it empty to keep the Coach switched off.

   firebase: the settings Firebase gives you for Google sign-in (see README.md, "Turning on Google sign-in").
     These values are meant to be public; Firebase's security rules protect the data.
     Leave it as null to keep sign-in switched off. */
window.SITE = {
  coachUrl: "",
  firebase: null
};
