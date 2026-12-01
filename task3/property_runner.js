const fs = require('node:fs');
const vscode = require('vscode');
async function run() {
 const fc = await import('/opt/comp6710-tools/node_modules/fast-check/lib/fast-check.js');
 const {format} = require('/workspace/.comp6710-compiled/extension.js');
 const rows=[];
 const arb=fc.record({selector:fc.stringMatching(/^[a-z]{1,8}$/),color:fc.constantFrom('red','blue','green'),size:fc.integer({min:0,max:100}),tabSize:fc.integer({min:2,max:8}),insertSpaces:fc.boolean()});
 async function apply(content, options) {
  const doc=await vscode.workspace.openTextDocument({language:'css',content});
  const range=new vscode.Range(doc.positionAt(0),doc.positionAt(content.length));
  const edits=format(doc,range,options);
  if(!Array.isArray(edits)||edits.length!==1||!edits[0].range.isEqual(range)) throw new Error('Expected one full-document edit');
  return edits[0].newText;
 }
 let i=0;
 const property=fc.asyncProperty(arb,async input=>{
  const css=`.${input.selector}{color:${input.color};margin:${input.size}px;}`;
  const options={tabSize:input.tabSize,insertSpaces:input.insertSpaces};
  let error='';
  try {const first=await apply(css,options); const second=await apply(first,options); if(first!==second) throw new Error('Formatting is not idempotent'); if(first.replace(/\s/g,'')!==css.replace(/\s/g,'')) throw new Error('CSS tokens changed');} catch(e){error=String(e).split('\n')[0];}
  for(const [name,value] of Object.entries({document:css,range:'full document',options})) rows.push({FilePath:'/workspace/src/extension.ts',TestCaseName:`format_${i+1}`,FunctionName:'format',Status:error?'Failed':'Passed',ExpectedValue:'Idempotent formatting, preserved tokens, valid full-document edit',ProvidedValue:JSON.stringify(value),ErrorMessage:error,FailureCategory:error?'ContractOrExecutionFailure':'',InputParamater:name});
  i++; return !error;
 });
 const result=await fc.check(property,{seed:6710,numRuns:100,endOnFailure:true});
 fs.writeFileSync('/tmp/comp6710-property-results.json',JSON.stringify(rows,null,2));
 console.log(`[COMP6710] cases=${i}; failed=${result.failed}; rows=${rows.length}`);
}
module.exports={run};
