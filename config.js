/* Market Lab website settings.

   coachUrl: the address of your Coach server (see coach-server/README.md), for example
     "https://market-lab-coach.your-name.workers.dev". Leave it empty to keep the Coach switched off.

   firebase: the settings Firebase gives you for Google sign-in (see README.md, "Turning on Google sign-in").
     These values are meant to be public; Firebase's security rules protect the data.
     Set it to null to switch sign-in off. */
window.SITE = {
  coachUrl: "",
  firebase: {
    apiKey: "AIzaSyA-aoyDo_OtIF5tgUVt3HXeR3KAbi8eddU",
    authDomain: "market-lab-8d114.firebaseapp.com",
    projectId: "market-lab-8d114",
    storageBucket: "market-lab-8d114.firebasestorage.app",
    messagingSenderId: "625426850743",
    appId: "1:625426850743:web:efd1a35a301e2cfac63e32"
  }
};
