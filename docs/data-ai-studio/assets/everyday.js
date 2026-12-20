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
  fact("dataset|data set","A dataset is a collection of related observations. In a typical table, each row is one observation and each column describes a variable.");
  fact("csv|csv file","A CSV file stores a table as text. Commas separate the fields in a row, and the first row often contains column names.","Attach a CSV here and ask how many rows it has.");
  fact("mode","The mode is the value that occurs most often.","In 2, 3, 3, 5 the mode is 3.");
  fact("outlier|outliers","An outlier is an observation far from the pattern of the other values. Check how it was recorded before deciding whether to exclude it.");
  fact("bayes rule|bayes theorem|bayes law|bayesian rule|bayesian theorem|bayes formula|bayesian updating",
    "Bayes’ rule updates the probability of a hypothesis A when you observe evidence B.\n\n**P(A | B) = P(B | A) × P(A) / P(B)**, where P(B) > 0.\n\nP(A) is the prior. P(B | A) is the likelihood of the evidence if A is true. P(A | B) is the updated probability, called the posterior.\n\n**Example** — Of 100 emails, 15 are spam. A filter flags 12 of those and 8 genuine emails. Before checking the flag, the chance of spam was 15%. Among flagged emails it is 12 / (12 + 8) = **60%**.",
    "The direction matters. P(flag | spam) is 12/15 = 80%, while P(spam | flag) is 12/20 = 60%.");
  fact("conditional probability","Conditional probability measures how likely A is among cases where B occurred. P(A | B) = P(A and B) / P(B), provided P(B) > 0.");
  fact("prior|prior probability","A prior is the probability assigned before accounting for the new evidence.");
  fact("posterior|posterior probability","A posterior is the probability after updating a prior with observed evidence using Bayes’ rule.");
  fact("likelihood","A likelihood measures how well different parameter values account for the observed data. It treats the data as fixed and varies the parameter.");
  fact("logistic regression","Logistic regression estimates the probability of a binary outcome. It models the log odds as a linear combination of predictors.","It can estimate the probability of a customer renewing a subscription.");
  fact("ridge regression","Ridge regression adds a penalty on squared coefficients to reduce overfitting. A larger penalty shrinks coefficients more strongly.");
  fact("null hypothesis","A null hypothesis is a specific claim tested against the data, such as equal population means. Failing to reject it does not prove it true.");
  fact("data leakage","Data leakage happens when training uses information that would be unavailable at prediction time, including information from test rows.","For example, estimate missing-value replacements on training rows only.");
  fact("probability","Probability describes how likely an event is, from 0 to 1.","A fair coin has a probability of 0.5 of landing heads.");
  fact("variance","Variance measures spread using squared distances from the mean. Population variance averages those squared distances. The usual sample variance divides their sum by the sample size minus one.");
  fact("confidence interval","A confidence interval gives a range of plausible values for a population quantity. Under the model assumptions, a 95% procedure captures the true value in about 95% of repeated samples.");
  fact("lasso|lasso regression","Lasso fits a regression with a penalty on the sum of absolute coefficient values. It can set some coefficients exactly to zero.");
  fact("cross validation|cross-validation","Cross-validation estimates performance on unseen data by fitting a model on part of the data and testing it on held-out observations across several splits.");
  fact("neural network|neural networks","A neural network uses connected layers of computations. Training adjusts the weights of those connections to reduce prediction errors.");
  fact("dna","DNA stores genetic information using a sequence of four chemical bases, abbreviated A, C, G and T.");
  fact("why do we have seasons|why are there seasons","Earth’s axis is tilted. As Earth orbits the Sun, the tilt changes the angle of sunlight and the length of daylight in each hemisphere.");
  fact("light year|light-year","A light-year is the distance light travels through a vacuum in one year, about 9.46 trillion kilometres.");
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
    const q = input.toLowerCase().trim().replace(/[?!.]+$/,"").replace(/\s+/g," ").replace(/(\d),(?=\d{3}(?!\d))/g,"$1").replace(/^(please |can you |could you )/,"").trim();
    if (/^(hi|hello|hey|hey there|namaste|good (morning|evening|afternoon)|hola)( studio| there| ai)?$/.test(q)) return "Hi! Ask me a question, try a calculation, or attach a spreadsheet or document.";
    if (/^(how are you|how's it going)$/.test(q)) return "I'm ready to help. What would you like to know?";
    if (/^(thanks|thank you|thank you so much)$/.test(q)) return "You're welcome!";
    if (/^(who are you|what is your name|what's your name|who (made|created|built) you|what can you do|help)$/.test(q)) return "I'm Data AI Studio by Sahil Lab. I can calculate, explain common topics and analyse files locally. Upload a table to audit its quality, compare predictions or interpret results.";
    if (/^(tell me a joke|joke|make me laugh)$/.test(q)) return "Why did the spreadsheet go to therapy? It had too many unresolved issues with its cells.";
    if (/^(what time is it|time|current time|what is the time|what's the time)( now)?$/.test(q)) return new Date().toLocaleTimeString(undefined,{hour:"numeric",minute:"2-digit"});
    if (/^(today|date|what day is it|what is the date|what's the date|today's date|what is today's date|what day is today)( today)?$/.test(q)) return new Date().toLocaleDateString(undefined,{dateStyle:"full"});
    const s = q.replace(/^(?:what is|what's|whats|who is|who was|explain|define|tell me about|calculate|how much is|which is|what are) /,"").replace(/^(the|an|a) /,"").replace(/ (in simple (words|terms)|please)$/,"").replace(/=$/,"").trim();
    const topic=s.replace(/[.?!]+$/,"").replace(/\bbayes[’']s?\s*/g,"bayes ").replace(/^(?:meaning of |formula for )/,"")
      .replace(/ (?:with (?:an? )?(?:simple )?example|in simple (?:terms|words)|please)$/,"")
      .replace(/ (?:in (?:one|two|three|a few|a|\d+) (?:short )?(?:sentences?|lines?|words?)|in (?:short|brief)|briefly|simply|to a beginner)$/,"");
    const pair = facts.get(topic);
    if (pair) return pair[0]+(pair[1] && (deep || pair[0].length<155) ? "\n\n"+pair[1] : "");
    const place = /^capital (?:city )?of (?:the )?(.+)$/.exec(s);
    if (place && capitals.has(place[1])) return "The capital is **"+capitals.get(place[1])+"**.";
    let m = /^(-?\d+(?:\.\d+)?)\s*(?:%|percent) (?:of )?(-?\d+(?:\.\d+)?)$/.exec(s);
    if (m) return format(+m[1]*+m[2]/100);
    m = /^(-?\d+(?:\.\d+)?) (?:is )?what (?:percent|percentage) of (-?\d+(?:\.\d+)?)$/.exec(s);
    if (m && +m[2] !== 0) return format(100 * +m[1] / +m[2]) + "%";
    m = /^(?:sqrt|square root of) ?(\d+(?:\.\d+)?)$/.exec(s);
    if (m) return format(Math.sqrt(+m[1]));
    m = /^(mean|average|sum|median) (?:of )?(-?\d+(?:\.\d+)?(?:[ ,]+-?\d+(?:\.\d+)?)+)$/.exec(s.replace(/ and /g," "));
    if (m) {
      const a=m[2].split(/[ ,]+/).map(Number).sort((a,b)=>a-b), total=a.reduce((x,y)=>x+y,0), mid=Math.floor(a.length/2);
      return format(m[1]==="sum"?total:m[1]==="median"?(a[mid]+a[Math.floor((a.length-1)/2)])/2:total/a.length);
    }
    m = /^(?:convert )?(-?\d+(?:\.\d+)?)\s*°?([a-z]+) (?:to|in) °?([a-z]+)$/.exec(s);
    if (m) {
      const alias = new Map(Object.entries({meter:"m",meters:"m",metres:"m",kilometers:"km",kilometres:"km",centimeters:"cm",centimetres:"cm",inch:"inches",foot:"ft",mile:"mi",kilograms:"kg",kilogram:"kg",grams:"g",pound:"lb",day:"days",hour:"hours",minute:"minutes",second:"seconds",celsius:"c",fahrenheit:"f"}));
      const v=m[1],a=alias.get(m[2])||m[2],b=alias.get(m[3])||m[3];
      const units=[{m:1,km:1000,cm:.01,mm:.001,mi:1609.344,miles:1609.344,ft:.3048,feet:.3048,inches:.0254},{kg:1,g:.001,lb:.45359237,lbs:.45359237,pounds:.45359237},{hours:3600,minutes:60,seconds:1,days:86400}];
      const u=units.find(t=>Object.hasOwn(t,a)&&Object.hasOwn(t,b));
      const n=u?+v*u[a]/u[b]:a==="c"&&b==="f"?+v*1.8+32:a==="f"&&b==="c"?(+v-32)/1.8:NaN;
      if (Number.isFinite(n)) return format(n)+" "+b;
    }
    return calculate(s);
  }
  function conceptual(input,columns) {
    const q=input.toLowerCase().trim().replace(/^(?:please |can you |could you )/,"");
    if(!/^(?:what (?:is|are|does)|what['’]s|explain|define|why|who|how (?:does|do|is)|tell me about|difference between)\b/.test(q))return false;
    if(/\b(?:my|our|this|these|your|dataset|spreadsheet|column|file|rows?|records?|in the data|in the table|by group)\b/.test(q))return false;
    const norm=x=>" "+x.toLowerCase().replace(/[^\p{L}\p{N}]+/gu," ").trim()+" ";
    const clean=norm(q);
    return !columns.some(c=>clean.includes(norm(c.name)));
  }
  return { answer, conceptual };
})();
