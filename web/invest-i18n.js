// Static controls and chart labels. All spoken values come from the server.
(() => {
  const copy = [
    ["Conversation","बातचीत","സംസാരം"],["Loan guide","लोन समझें","വായ്പാ സഹായി"],
    ["SIP lab","SIP अभ्यास","SIP പരിശീലനം"],["Try a reply","जवाब दें","മറുപടി നൽകൂ"],
    ["Review","समीक्षा","പരിശോധന"],["Light mode","उजला रंग","വെളിച്ചം"],["Dark mode","गहरा रंग","ഇരുണ്ട നിറം"],
    ["Mutual fund practice","म्यूचुअल फ़ंड अभ्यास","മ്യൂച്വൽ ഫണ്ട് പരിശീലനം"],
    ["Fictional prices · No trades or advice","काल्पनिक भाव · कोई लेनदेन या सलाह नहीं","സാങ്കൽപ്പിക വിലകൾ · ഇടപാടോ ഉപദേശമോ ഇല്ല"],
    ["Ask in","भाषा","ഭാഷ"],["01 / Monthly SIP","01 / मासिक SIP","01 / പ്രതിമാസ SIP"],
    ["Same start.","एक ही शुरुआत।","ഒരേ തുടക്കം."],["Different endings.","अलग नतीजे।","രണ്ട് ഫലങ്ങൾ."],
    ["Both funds start and finish at ₹100 per unit. Put in the same sum every month. Would you get the same result?",
     "दोनों फ़ंड में शुरू और अंत का भाव ₹100 है। हर महीने एक ही रकम लगाएँ तो क्या नतीजा भी एक होगा?",
     "തുടക്കത്തിലും അവസാനത്തിലും രണ്ട് ഫണ്ടിനും യൂണിറ്റിന് ₹100. എല്ലാ മാസവും ഒരേ തുക ഇട്ടാൽ തിരികെ കിട്ടുന്നതും ഒരുപോലെയാകുമോ?"],
    ["Both funds started at ₹100. After the last purchase they fell from ₹100 to ₹80. Did the monthly plan prevent a loss?",
     "आखिरी खरीद के बाद दोनों का भाव ₹100 से ₹80 हो गया। क्या मासिक SIP से नुकसान रुक गया?",
     "അവസാന വാങ്ങലിന് ശേഷം രണ്ട് വിലകളും ₹100ൽ നിന്ന് ₹80 ആയി. എല്ലാ മാസവും നിക്ഷേപിച്ചത് നഷ്ടം തടഞ്ഞോ?"],
    ["Try by voice","बोलकर देखें","സംസാരിക്കാം"],["End mic","माइक बंद करें","മൈക്ക് നിർത്തൂ"],
    ["Mic available","माइक उपलब्ध है","മൈക്ക് ലഭ്യമാണ്"],["Mic offline · Try typing","माइक बंद है · लिखकर देखें","മൈക്ക് ലഭ്യമല്ല · ടൈപ്പ് ചെയ്യൂ"],
    ["Checking mic service…","माइक सेवा जाँच रहे हैं…","മൈക്ക് സേവനം പരിശോധിക്കുന്നു…"],
    ["Voice starts a fresh ₹1,000 example. Sarvam processes speech. Use fictional figures only.",
     "माइक पर नया ₹1,000 का उदाहरण शुरू होगा। Sarvam आवाज़ समझता है। सिर्फ़ काल्पनिक रकम बताइए।",
     "മൈക്ക് തുറന്നാൽ പുതിയ ₹1,000 ഉദാഹരണം തുടങ്ങും. ശബ്ദം Sarvam കൈകാര്യം ചെയ്യും. സാങ്കൽപ്പിക തുക മാത്രം പറയൂ."],
    ["Or type a question","या सवाल लिखिए","അല്ലെങ്കിൽ ചോദ്യം എഴുതൂ"],
    ["Invest 2000 a month","हर महीने 2000 रुपये","മാസം 2000 രൂപ"],
    ["Ask","पूछें","ചോദിക്കൂ"],["What is a SIP?","SIP क्या है?","SIP എന്താണ്?"],
    ["Explain NAV","NAV समझें","NAV അറിയാം"],["Check budget","बजट देखें","ബജറ്റ് നോക്കൂ"],
    ["Quiz me","सवाल पूछो","ചോദ്യം ചോദിക്കൂ"],["Exit quiz","सवाल छोड़ो","ചോദ്യം ഒഴിവാക്കൂ"],
    ["Reload example","फिर खोलें","വീണ്ടും തുറക്കൂ"],["12 monthly purchases","12 महीने की खरीद","12 മാസത്തെ വാങ്ങൽ"],
    ["Reset all","फिर से शुरू","വീണ്ടും തുടങ്ങൂ"],["SIP per month (₹)","मासिक SIP (₹)","മാസത്തെ SIP (₹)"],
    ["Apply","बदलें","മാറ്റൂ"],["Contributed per path","हर उदाहरण में निवेश","ഓരോ ഫണ്ടിലും ഇട്ട തുക"],
    ["Unit price","यूनिट का भाव","വില"],["Value","कुल मूल्य","മൂല്യം"],
    ["Tap or drag to inspect a month","महीना चुनें या खिसकाएँ","മാസം തൊട്ടോ വലിച്ചോ തിരഞ്ഞെടുക്കൂ"],
    ["Unit price by month","महीने के हिसाब से भाव","ഓരോ മാസത്തെയും വില"],
    ["Account value by month","महीने के हिसाब से मूल्य","ഓരോ മാസത്തെയും മൂല്യം"],
    ["Use arrow keys to explore months. End shows the value after the final purchase.",
     "महीने बदलने के लिए तीर दबाएँ। आखिरी खरीद के बाद का मूल्य देखने के लिए End दबाएँ।",
     "മാസം മാറ്റാൻ അമ്പടയാളങ്ങൾ ഉപയോഗിക്കൂ. അവസാന വാങ്ങലിനു ശേഷമുള്ള മൂല്യത്തിന് End അമർത്തൂ."],
    ["Month","महीना","മാസം"],["End","अंत","അവസാനം"],
    ["units held","कुल यूनिट","ആകെ യൂണിറ്റ്"],["units bought","खरीदी यूनिट","വാങ്ങിയ യൂണിറ്റ്"],
    ["units","यूनिट","യൂണിറ്റ്"],["loss","नुकसान","നഷ്ടം"],["gain","लाभ","ലാഭം"],["change","अंतर","വ്യത്യാസം"],
    ["After purchase 12, both fall to ₹80 per unit. No new units are bought.","12वीं खरीद के बाद भाव ₹80 हो गया। अब कोई नई खरीद नहीं।","12 തവണ വാങ്ങിയ ശേഷം വില ₹80 ആയി. പുതിയ വാങ്ങൽ ഇല്ല."],
    ["Both end at ₹100. Dip bought more units at lower prices.","दोनों का आखिरी भाव ₹100 है। Dip में कम भाव पर ज़्यादा यूनिट मिलीं।","അവസാനം രണ്ടിനും ₹100. കുറഞ്ഞ വിലയ്ക്ക് Dip ൽ കൂടുതൽ യൂണിറ്റ് കിട്ടി."],
    ["Undo the drop","गिरावट हटाएँ","ഇടിവ് മാറ്റൂ"],["Drop both by 20%","दोनों 20% गिराएँ","രണ്ടും 20% കുറയ്ക്കൂ"],
    ["02 / Leela’s cash flow","02 / लीला का बजट","02 / ലീലയുടെ ബജറ്റ്"],
    ["Can the same month cover both?","क्या महीने में दोनों के लिए पैसे हैं?","രണ്ടിനും പണം തികയുമോ?"],
    ["A fifth payment changes the answer.","पाँचवीं किस्त से हिसाब बदलता है।","അഞ്ചാം തവണ വരുമ്പോൾ കണക്ക് മാറുന്നു."],
    ["Imagine sample A is active. Subtract one SIP and each weekly payment from the amount after essentials. No carryover or fund withdrawals.",
     "लोन A में ज़रूरी खर्च के बाद बची रकम से एक SIP और हफ्ते की किस्तें घटाएँ। पिछली बचत और फ़ंड से निकासी शामिल नहीं हैं।",
     "വായ്പ A എടുത്തതായി കരുതൂ. ചെലവ് കഴിഞ്ഞ തുകയിൽ നിന്ന് ഒരു SIP യും ആഴ്ചത്തവണകളും കുറയ്ക്കൂ. മുൻമാസത്തെ മിച്ചമോ ഫണ്ടിൽ നിന്നുള്ള പണമോ ഉൾപ്പെടുത്തിയിട്ടില്ല."],
    ["After essentials (₹)","खर्च के बाद (₹)","ചെലവ് കഴിഞ്ഞ് (₹)"],
    ["Four payments","चार किस्तें","നാല് തവണ"],["Five payments","पाँच किस्तें","അഞ്ച് തവണ"],
    ["short","कम","കുറവ്"],["left","बाकी","ബാക്കി"],["Exact fit","पूरी रकम खर्च","കൃത്യം"],
    ["How the example works and what it leaves out","उदाहरण का हिसाब और सीमाएँ","കണക്കും പരിമിതികളും"],
    ["Market risk includes the loss of principal. Fictional examples only.","निवेश की रकम घट सकती है। सभी उदाहरण काल्पनिक हैं।","നിക്ഷേപിച്ച പണം നഷ്ടപ്പെട്ടേക്കാം. ഇവ സാങ്കൽപ്പിക ഉദാഹരണങ്ങളാണ്."],
    ["Return to the loan guide","लोन गाइड पर लौटें","വായ്പാ സഹായിയിലേക്ക്"],
    ["Yes","हाँ","അതെ"],["No","नहीं","ഇല്ല"],["More units","ज़्यादा यूनिट","കൂടുതൽ യൂണിറ്റ്"],
    ["Fewer units","कम यूनिट","കുറവ്"],["Quick check · 1 of 2","सवाल 1 / 2","ചോദ്യം 1 / 2"],
    ["Quick check · 2 of 2","सवाल 2 / 2","ചോദ്യം 2 / 2"],["Try again","फिर से","വീണ്ടും ശ്രമിക്കൂ"],
    ["Practice complete","अभ्यास पूरा","പരിശീലനം പൂർത്തിയായി"],["Practice only","सिर्फ़ अभ्यास","പരിശീലനം മാത്രം"],
    ["Cash flow","बजट","ബജറ്റ്"],["Market drop","गिरावट","വിപണിയിലെ ഇടിവ്"],["Two paths","दो उदाहरण","രണ്ട് ഉദാഹരണങ്ങൾ"],
    ["Practice stopped","अभ्यास बंद","പരിശീലനം നിർത്തി"],["Keep it fictional","सिर्फ़ उदाहरण दें","ഉദാഹരണം മാത്രം പറയൂ"],
    ["Samjho is speaking. Your mic is paused.","समझो बोल रही है। माइक रुका है।","സംസാരം തീരുന്നതുവരെ മൈക്ക് നിശ്ശബ്ദമാണ്."],
    ["Listening. Speak now.","सुन रही हूँ। अब बोलिए।","കേൾക്കുന്നു. പറയൂ."],
    ["Resume mic","माइक फिर चालू करें","മൈക്ക് വീണ്ടും തുടങ്ങുക"],
    ["Waiting for Samjho. Your mic is paused.","जवाब आने तक माइक रुका है।","മറുപടി വരുന്നതുവരെ മൈക്ക് നിശ്ശബ്ദമാണ്."],
    ["Checking your microphone...","माइक जाँच रहे हैं…","മൈക്ക് പരിശോധിക്കുന്നു…"],
    ["Reconnecting your microphone...","माइक फिर जोड़ रहे हैं…","മൈക്ക് വീണ്ടും ബന്ധിപ്പിക്കുന്നു…"],
    ["Microphone muted. Unmute it on your device.","माइक बंद है। अपने डिवाइस पर चालू करें।","മൈക്ക് ഓഫാണ്. ഉപകരണത്തിൽ മൈക്ക് ഓണാക്കുക."],
    ["Microphone audio stopped. Choose Resume mic.","आवाज़ रुक गई। माइक फिर चालू करें।","ശബ്ദം നിലച്ചു. മൈക്ക് വീണ്ടും തുടങ്ങുക."],
    ["Browser audio paused. Choose Resume mic.","ब्राउज़र की आवाज़ रुकी है। माइक फिर चालू करें।","ബ്രൗസറിൽ ശബ്ദം നിലച്ചു. മൈക്ക് വീണ്ടും തുടങ്ങുക."],
    ["Could not reconnect the microphone. Choose Resume mic.","माइक नहीं जुड़ा। माइक फिर चालू करें।","മൈക്ക് ബന്ധിപ്പിക്കാനായില്ല. മൈക്ക് വീണ്ടും തുടങ്ങുക."],
    ["Connecting...","जुड़ रहे हैं…","ബന്ധിപ്പിക്കുന്നു…"],["Session complete.","अभ्यास पूरा।","പരിശീലനം പൂർത്തിയായി."],
    ["Session ended.","अभ्यास बंद।","പരിശീലനം നിർത്തി."],
    ["Asking for your microphone...","माइक की अनुमति दें…","മൈക്ക് അനുമതി നൽകൂ…"]
  ];
  const labels = new Map(copy.map(line => [line[0],line]));
  const locale = () => $("language").value;
  const t = text => labels.get(text)?.[{en:0,hi:1,ml:2}[locale()]] ?? text;
  const nodes = [];
  // Pick up only known static text before the first response. Preserve nested controls.
  const walker = document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const node = walker.currentNode, original = node.data;
    if (labels.has(original.trim())) nodes.push({node,original});
  }
  const explanation = {
    hi:[
      "SIP में नियमित अंतराल पर म्यूचुअल फ़ंड में तय रकम लगती है। NAV एक यूनिट का मूल्य है। हर महीने रकम को उस महीने के NAV से भाग दें। सभी यूनिट जोड़कर आखिरी भाव से गुणा करें। गिरावट आखिरी खरीद के बाद लागू होती है।",
      "Dip और Rally काल्पनिक हैं। कम भाव पर ज़्यादा यूनिट मिलती हैं, फिर भी नुकसान हो सकता है। दोनों में अलग-अलग एक ही रकम लगती है। हिसाब पूरे अंश से होता है। स्क्रीन पर यूनिट दो दशमलव तक और रकम निकटतम रुपये तक है। कर, शुल्क, निकासी खर्च, वितरण और तारीख के बदलाव शामिल नहीं हैं।",
      "यहाँ मासिक SIP ₹100 से ₹10,000 और ज़रूरी खर्च के बाद ₹0 से ₹50,000 का उदाहरण दें। चार या पाँच किस्तें देखें। यह निवेश का सुझाव या क्षमता का आकलन नहीं है। कोई असली निवेश, ऑर्डर या निर्णय दर्ज नहीं होता। ",
      "लोन कैलेंडर", "और जानें"
    ],
    ml:[
      "മ്യൂച്വൽ ഫണ്ടിൽ കൃത്യമായ ഇടവേളകളിൽ നിശ്ചിത തുക നിക്ഷേപിക്കുന്ന രീതിയാണ് SIP. ഒരു യൂണിറ്റിന്റെ മൂല്യമാണ് NAV. ഓരോ മാസവും തുകയെ അന്നത്തെ NAV കൊണ്ട് ഹരിക്കൂ. എല്ലാ യൂണിറ്റുകളും കൂട്ടി അവസാന വില കൊണ്ട് ഗുണിക്കൂ. പന്ത്രണ്ടാം വാങ്ങലിനു ശേഷമാണ് വില ഇടിയുന്നത്.",
      "Dip, Rally എന്നിവ സാങ്കൽപ്പികമാണ്. വില കുറയുമ്പോൾ കൂടുതൽ യൂണിറ്റുകൾ കിട്ടിയാലും നഷ്ടം വരാം. രണ്ടിലും തുക ഒരേപോലെയാണ്. കൃത്യമായ ഭിന്നസംഖ്യ ഉപയോഗിച്ചാണ് കണക്ക്. പ്രദർശനത്തിന് യൂണിറ്റുകൾ രണ്ട് ദശാംശത്തിലും തുക അടുത്ത രൂപയിലും കാണിക്കുന്നു. നികുതി, ഫീസ്, പിൻവലിക്കൽ ചെലവ്, വിതരണങ്ങൾ, തീയതി മാറ്റങ്ങൾ എന്നിവ ഉൾപ്പെട്ടിട്ടില്ല.",
      "ഇവിടെ മാസ SIP ₹100 മുതൽ ₹10,000 വരെയും ചെലവിനു ശേഷമുള്ള തുക ₹0 മുതൽ ₹50,000 വരെയും ആകാം. നാല്, അഞ്ച് തവണകളുള്ള മാസങ്ങൾ താരതമ്യം ചെയ്യൂ. നിക്ഷേപം യോജിക്കുമോ എന്ന് ഇത് തീരുമാനിക്കില്ല. യഥാർത്ഥ ഫണ്ടോ ഇടപാടോ സ്ഥിരം രേഖയോ ഇല്ല. ",
      "വായ്പാ കലണ്ടർ", "കൂടുതൽ അറിയാം"
    ]
  };
  const paragraphs = [...document.querySelectorAll("#method p")];
  const originals = paragraphs.map(p => [...p.childNodes]);
  function localize() {
    const lang = locale();
    document.documentElement.lang = lang;
    document.title = "Samjho | " + t("SIP lab");
    for (const {node,original} of nodes) node.data = original.replace(original.trim(),t(original.trim()));
    $("question").placeholder = t("Invest 2000 a month");
    for (const a of document.querySelectorAll('nav a,footer a,.brand')) {
      const href = new URL(a.href);
      if (href.pathname !== "/lender") href.searchParams.set("lang",lang);
      a.href = href.href;
    }
    paragraphs.forEach((p,i)=>p.replaceChildren(...originals[i]));
    if (lang !== "en") {
      const lines = explanation[lang];
      const calendar = paragraphs[2].querySelector("a").cloneNode();
      calendar.href = "/guide?lang="+lang+"#calendar";
      calendar.textContent = lines[3];
      paragraphs[0].textContent = lines[0];
      paragraphs[1].textContent = lines[1];
      paragraphs[2].replaceChildren(lines[2],calendar);
      const sources = [...paragraphs[3].querySelectorAll("a")];
      paragraphs[3].replaceChildren(lines[4]+" · ", sources[0], " · ", sources[1], " · ", sources[2]);
    }
    setThemeLabel();
  }
  function setThemeLabel() {
    $("theme").textContent = t(document.documentElement.classList.contains("light") ? "Dark mode" : "Light mode");
  }
  $("theme").addEventListener("click",setThemeLabel);
  window.sipUI = {t,localize};
})();
