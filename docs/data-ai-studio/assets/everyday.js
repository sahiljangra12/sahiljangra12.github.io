// Small offline answers. Never execute an expression as JavaScript.
const Everyday = (() => {
  const facts = new Map();
  function fact(names, explanation, example) {
    for (const name of names.split("|")) facts.set(name, [explanation, example]);
  }
  fact("ai|artificial intelligence","Artificial intelligence is software that performs tasks such as recognizing patterns, understanding language or making predictions.","A phone can recognize a spoken question and turn it into text.");
  fact("machine learning|ml","Machine learning uses examples to learn patterns that can help make predictions on new data.","A model can learn from past home sales to estimate a price for a new listing.");
  fact("data science","Data science combines statistics, programming and subject knowledge to answer questions using data.","You might combine satellite images and temperature readings to study urban heat.");
  fact("python","Python is a programming language used for data analysis, automation and web applications.","In Python, sum([2, 4, 6]) returns 12.");
  fact("sql","SQL is a language for querying and updating relational databases.","SELECT COUNT(*) FROM orders counts the rows in the orders table.");
  fact("mean|average","The arithmetic mean is the sum of the values divided by their count.","For 2, 3 and 10 the mean is 15 ÷ 3 = 5.");
  fact("median","The median is the middle value after sorting. For an even count, average the two middle values.","For 2, 3 and 10 the median is 3.");
  fact("standard deviation","Standard deviation measures how spread out values are around their mean, in the original units.","Two classes can have the same average score but very different spreads.");
  fact("correlation","Correlation measures how two variables vary together. Pearson correlation ranges from −1 to 1 and describes a linear relationship. Correlation alone cannot establish causation.","Sales of ice cream and sunscreen may both rise in hot weather.");
  fact("regression|linear regression","Regression estimates how an outcome varies with one or more predictors. Linear regression fits a model linear in its coefficients.","A simple example predicts electricity use from outdoor temperature.");
  fact("p-value|p value","A p-value is the probability, assuming the null model, of a result at least as extreme as the observed one under the chosen test.","A p-value of 0.03 does not mean the null hypothesis has a 3% chance of being true.");
  fact("overfitting","Overfitting happens when a model learns quirks of its training data that hurt its performance on new examples.","Check performance on held-out data and consider a simpler model or regularization.");
  fact("photosynthesis","Photosynthesis lets plants, algae and certain bacteria use light energy to make sugars from carbon dioxide and water.","Plants release oxygen as part of this process.");
  fact("gravity","Gravity is the attraction associated with mass and energy.","It keeps the Moon in orbit around Earth.");
  fact("climate change","Climate change is a long-term shift in average weather patterns. Human greenhouse gas emissions are the main driver of recent global warming.","Burning fossil fuels adds carbon dioxide to the atmosphere, trapping more heat.");
  fact("why is the sky blue|why is sky blue","Air molecules scatter shorter wavelengths of sunlight more strongly. That sends blue light toward your eyes from many directions.","Near sunset, light travels through more air and more of the blue light scatters away, leaving warmer colors.");
  fact("largest planet|biggest planet|largest planet in the solar system","Jupiter is the largest planet in our solar system.");
  fact("largest ocean|largest ocean on earth","The Pacific Ocean is the largest ocean on Earth.");
  fact("albert einstein|einstein","Albert Einstein was a physicist who developed the theories of special and general relativity.");
  fact("water","Water is a compound made of hydrogen and oxygen. Its chemical formula is H₂O.");
  const capitals = new Map(Object.entries({india:"New Delhi",france:"Paris",japan:"Tokyo",canada:"Ottawa",china:"Beijing",australia:"Canberra",italy:"Rome",germany:"Berlin",spain:"Madrid",brazil:"Brasília",nepal:"Kathmandu",pakistan:"Islamabad",bangladesh:"Dhaka",usa:"Washington, D.C.",us:"Washington, D.C.","united states":"Washington, D.C.","united states of america":"Washington, D.C.",uk:"London","united kingdom":"London",england:"London",maryland:"Annapolis",haryana:"Chandigarh",punjab:"Chandigarh"}));
  const format = n => Number.isFinite(n) ? Number(n.toPrecision(12)).toString() : null;
  function calculate(s) {
    s = s.replace(/×|\bx\b/g,"*").replace(/÷/g,"/").replace(/−/g,"-").replace(/\bplus\b/g,"+").replace(/\bminus\b/g,"-").replace(/\b(?:times|multiplied by)\b/g,"*").replace(/\bdivided by\b/g,"/");
    if (s.length > 150 || !/^[\d\s.()+*/^-]+$/.test(s)) return null;
    const t = s.match(/\d+\.?\d*|\.\d+|\S/g) || [];
    let i = 0;
    function expr(min = 0) {
      const first = t[i++];
      let n;
      if (first === "(") { n = expr(); if (t[i++] !== ")") throw Error(); }
      else if (first === "-" || first === "+") n = (first === "-" ? -1 : 1) * expr(3);
      else { n = Number(first); if (!Number.isFinite(n)) throw Error(); }
      while (i < t.length) {
        const op = t[i], p = ({"+":1,"-":1,"*":2,"/":2,"^":3})[op];
        if (!p || p < min) break;
        i++;
        const b = expr(p + (op === "^" ? 0 : 1));
        n = op === "+" ? n+b : op === "-" ? n-b : op === "*" ? n*b : op === "/" ? n/b : n**b;
        if (!Number.isFinite(n)) throw Error();
      }
      return n;
    }
    try { const n = expr(); return i === t.length ? format(n) : null; } catch { return null; }
  }
  function answer(input, deep=false) {
    const q = input.toLowerCase().trim().replace(/[?!]+$/,"").replace(/\s+/g," ").replace(/^(please |can you |could you )/,"").trim();
    if (/^(hi|hello|hey|hey there|namaste|good (morning|evening|afternoon)|hola)( studio| there| ai)?$/.test(q)) return "Hi! Ask me a question, try a calculation, or attach a spreadsheet or document.";
    if (/^(how are you|how's it going)$/.test(q)) return "I'm ready to help. What would you like to know?";
    if (/^(thanks|thank you|thank you so much)$/.test(q)) return "You're welcome!";
    if (/^(who are you|what is your name|what's your name|who (made|created|built) you|what can you do|help)$/.test(q)) return "I'm Data AI Studio by Sahil Lab. I can calculate, explain common topics and analyse files locally. Choose **On this device** to download a language model for broader conversations.";
    if (/^(tell me a joke|joke|make me laugh)$/.test(q)) return "Why did the spreadsheet go to therapy? It had too many unresolved issues with its cells.";
    if (/^(what time is it|time|current time|what is the time|what's the time)( now)?$/.test(q)) return new Date().toLocaleTimeString(undefined,{hour:"numeric",minute:"2-digit"});
    if (/^(today|date|what day is it|what is the date|what's the date|today's date|what is today's date|what day is today)( today)?$/.test(q)) return new Date().toLocaleDateString(undefined,{dateStyle:"full"});
    const s = q.replace(/^(?:what is|what's|whats|who is|who was|explain|define|tell me about|calculate|how much is|which is|what are) /,"").replace(/^(the|an|a) /,"").replace(/ (in simple (words|terms)|please)$/,"").replace(/=$/,"").trim();
    const pair = facts.get(s);
    if (pair) return pair[0]+(pair[1] && (deep || pair[0].length<155) ? "\n\n"+pair[1] : "");
    const place = /^capital (?:city )?of (?:the )?(.+)$/.exec(s);
    if (place && capitals.has(place[1])) return "The capital is **"+capitals.get(place[1])+"**.";
    let m = /^(-?\d+(?:\.\d+)?)\s*(?:%|percent) (?:of )?(-?\d+(?:\.\d+)?)$/.exec(s);
    if (m) return format(+m[1]*+m[2]/100);
    m = /^(?:sqrt|square root of) ?(\d+(?:\.\d+)?)$/.exec(s);
    if (m) return format(Math.sqrt(+m[1]));
    m = /^(mean|average|sum|median) (?:of )?(-?\d+(?:\.\d+)?(?:[ ,]+-?\d+(?:\.\d+)?)+)$/.exec(s.replace(/ and /g," "));
    if (m) {
      const a=m[2].split(/[ ,]+/).map(Number).sort((a,b)=>a-b), total=a.reduce((x,y)=>x+y,0), mid=Math.floor(a.length/2);
      return format(m[1]==="sum"?total:m[1]==="median"?(a[mid]+a[Math.floor((a.length-1)/2)])/2:total/a.length);
    }
    m = /^(?:convert )?(-?\d+(?:\.\d+)?)\s*°?([a-z]+) (?:to|in) °?([a-z]+)$/.exec(s);
    if (m) {
      const [,v,a,b]=m;
      const units=[{m:1,km:1000,cm:.01,mm:.001,mi:1609.344,miles:1609.344,ft:.3048,feet:.3048,inches:.0254},{kg:1,g:.001,lb:.45359237,lbs:.45359237,pounds:.45359237},{hours:3600,minutes:60,seconds:1,days:86400}];
      const u=units.find(t=>Object.hasOwn(t,a)&&Object.hasOwn(t,b));
      const n=u?+v*u[a]/u[b]:a==="c"&&b==="f"?+v*1.8+32:a==="f"&&b==="c"?(+v-32)/1.8:NaN;
      if (Number.isFinite(n)) return format(n)+" "+b;
    }
    return calculate(s);
  }
  return { answer };
})();
