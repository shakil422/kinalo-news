const bn=n=>String(n).replace(/\d/g,d=>'০১২৩৪৫৬৭৮৯'[d]);
const days=['রবিবার','সোমবার','মঙ্গলবার','বুধবার','বৃহস্পতিবার','শুক্রবার','শনিবার'];
const months=['জানুয়ারি','ফেব্রুয়ারি','মার্চ','এপ্রিল','মে','জুন','জুলাই','আগস্ট','সেপ্টেম্বর','অক্টোবর','নভেম্বর','ডিসেম্বর'];
document.addEventListener('DOMContentLoaded',()=>{
 const d=new Date(),el=document.getElementById('bn-date');
 if(el)el.textContent=`${days[d.getDay()]}, ${bn(d.getDate())} ${months[d.getMonth()]} ${bn(d.getFullYear())}`;
 const ee=document.getElementById('en-date');if(ee)ee.textContent=d.toLocaleDateString('en-GB',{weekday:'long',day:'numeric',month:'long',year:'numeric'});
 document.querySelectorAll('.yr').forEach(e=>e.textContent=bn(d.getFullYear()));
});
