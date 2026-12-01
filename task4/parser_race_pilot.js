const fs = require('node:fs');
const { Parser } = require('/workspace/out/parser.js');
const configs = {javascript:{lineComment:'//'},python:{lineComment:'#'}};
function fixture(get) {
  return Object.assign(Object.create(Parser.prototype), {
    configuration:{GetCommentConfiguration:get}, tags:[{escapedTag:'TODO',tag:'TODO',ranges:[]}],
    contributions:{highlightPlainText:false,multilineComments:false}, expression:'', delimiter:'',
    blockCommentStart:'',blockCommentEnd:'',highlightSingleLineComments:true,
    highlightMultilineComments:false,highlightJSDoc:false,isPlainText:false,
    ignoreFirstLine:false,supportedLanguage:true
  });
}
function snapshot(p) {
  return {expression:p.expression,delimiter:p.delimiter,ignoreFirstLine:p.ignoreFirstLine,
    supportedLanguage:p.supportedLanguage,isPlainText:p.isPlainText,highlightJSDoc:p.highlightJSDoc};
}
async function sequential(order) {
  const p=fixture(async lang=>configs[lang]);
  for(const lang of order) await p.SetRegex(lang);
  return snapshot(p);
}
async function run() {
  const fc=await import('/opt/comp6710-tools/node_modules/fast-check/lib/fast-check.js');
  const orders=[['javascript','python'],['python','javascript']];
  const expected=await Promise.all(orders.map(sequential));
  let witness=null;
  const property=fc.asyncProperty(fc.scheduler(), async s=>{
    const p=fixture(lang=>s.schedule(Promise.resolve(configs[lang]),lang));
    const pending=orders[0].map(lang=>p.SetRegex(lang));
    await s.waitAll(); await Promise.all(pending);
    const actual=snapshot(p);
    const valid=expected.some(e=>JSON.stringify(e)===JSON.stringify(actual));
    if(!valid) witness={actual,expected,schedule:s.report()};
    return valid;
  });
  const result=await fc.check(property,{seed:6710,numRuns:100});
  const report={function:'Parser.SetRegex',file:'src/parser.ts',failed:result.failed,numRuns:result.numRuns,seed:result.seed,path:result.counterexamplePath,numShrinks:result.numShrinks,witness,error:result.errorInstance?String(result.errorInstance):null};
  fs.writeFileSync('/tmp/comp6710-race-pilot.json',JSON.stringify(report,null,2));
  console.log(JSON.stringify(report,null,2));
}
module.exports={run};
