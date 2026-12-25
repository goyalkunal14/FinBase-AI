"use strict";
const $=id=>document.getElementById(id);
const signup=location.pathname==="/signup";
$(signup?"signupTab":"signinTab").classList.add("active");
$(signup?"signupTab":"signinTab").setAttribute("aria-current","page");
if(signup){
 document.title="Create account | FinBase AI";
 $("authTitle").textContent="Create your account";$("authLead").textContent="Start exploring the financial knowledge base.";
 $("nameField").classList.remove("hidden");$("name").required=true;$("name").minLength=2;
 $("confirmField").classList.remove("hidden");$("confirmPassword").required=true;$("confirmPassword").minLength=10;
 $("passwordHint").classList.remove("hidden");$("password").minLength=10;$("password").autocomplete="new-password";$("password").placeholder="At least 10 characters";
 $("authSubmit").innerHTML="Create account <span>→</span>";$("authSwitch").innerHTML='Already registered? <a href="/signin">Sign in</a>';
}
$("showPassword").onclick=()=>{const show=$("password").type==="password";$("password").type=show?"text":"password";$("showPassword").textContent=show?"Hide":"Show";$("showPassword").setAttribute("aria-label",show?"Hide password":"Show password")};
function error(message){$("authError").textContent=message;$("authError").classList.remove("hidden")}
$("authForm").onsubmit=async event=>{
 event.preventDefault();$("authError").classList.add("hidden");
 const password=$("password").value;
 if(signup&&password!==$("confirmPassword").value){error("Passwords do not match.");return}
 const payload={email:$("email").value.trim(),password};if(signup)payload.name=$("name").value.trim();
 const button=$("authSubmit");button.disabled=true;button.textContent=signup?"Creating account…":"Signing in…";
 try{const r=await fetch(`/api/auth/${signup?"signup":"signin"}`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});const body=await r.json();if(!r.ok)throw Error(typeof body.detail==="string"?body.detail:"Please check the entered information.");location.replace("/")}
 catch(e){error(e.message||"Unable to connect. Please try again.");button.disabled=false;button.textContent=signup?"Create account →":"Sign in →"}
};
