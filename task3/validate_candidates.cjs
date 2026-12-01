const fs = require('node:fs');
const path = require('node:path');
const ts = require('ts-morph').ts;
const fc = require('fast-check');
const vm = require('node:vm');
const root = process.cwd();
const cache = new Map();
function load(rel) {
  const file = path.resolve(root,'dataset',rel);
  if(cache.has(file)) return cache.get(file).exports;
  const mod = {exports:{}}; cache.set(file,mod);
  const code = ts.transpileModule(fs.readFileSync(file,'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020}}).outputText;
  const req = name => {
    if(name==='path'||name==='fs') return require(name);
    if(name==='vscode'||name==='fs-extra'||name==='./settingsUtil') return {};
    if(name==='./python') return load(path.relative(path.join(root,'dataset'),path.resolve(path.dirname(file),'python.ts')));
    throw Error('Unexpected dependency: '+name);
  };
  vm.runInNewContext(code,{exports:mod.exports,module:mod,require:req,console,Buffer},{filename:file,timeout:5000});
  return mod.exports;
}
const letters=fc.array(fc.constantFrom(...'abcdefghijklmnopqrstuvwxyz'),{minLength:1,maxLength:12}).map(x=>x.join(''));
const plans=[
 {file:'microsoft-vscode-livepreview/src/utils/pathUtil.ts',name:'EscapePathParts',arb:letters.map(x=>x+'%.html'),invoke:(m,x)=>m.PathUtil.EscapePathParts(x),expected:x=>encodeURI(x),description:'Raw filename percent character must be encoded'},
 {file:'clinyong-vscode-css-modules/src/utils/path.ts',name:'findImportModule',arb:letters.map(x=>x+'$'),invoke:(m,x)=>m.findImportModule(`import ${x} from "./style.css";`,x),expected:()=> './style.css',description:'Valid JavaScript identifier with dollar sign matches literal import'},
 {file:'njqdev-vscode-python-typehint/src/typeSearch.ts',name:'classWithSameName',arb:letters.map(x=>'É'+x),invoke:(m,x)=>m.TypeSearch.classWithSameName(x,`class ${x}:\n    pass`),expected:x=>x,description:'Valid Unicode Python class identifier matches its declaration'}
];
const results=[];
for(const p of plans){
 try {
 const m=load(p.file); let calls=0;
 const observe=x=>{try{return {value:p.invoke(m,x)}}catch(e){return {error:String(e)}}};
 const baseline=p.name==='EscapePathParts'?'example.html':p.name==='findImportModule'?'styles':'Example';
 const base=observe(baseline); if(base.error||base.value!==p.expected(baseline)) throw Error('Baseline failed: '+JSON.stringify(base));
 const r=fc.check(fc.property(p.arb,x=>{calls++;const a=observe(x);return !a.error&&a.value===p.expected(x)}),{seed:6710,numRuns:100});
 const x=r.counterexample?.[0];
 results.push({FilePath:path.join(root,'dataset',p.file),FunctionName:p.name,property:p.description,status:r.failed?'CandidateReproduced':'Passed',seed:r.seed,path:r.counterexamplePath,numRuns:r.numRuns,numShrinks:r.numShrinks,executions:calls,counterexample:x??null,expected:x===undefined?null:p.expected(x),observed:x===undefined?null:observe(x),baseline:base});
 }catch(e){results.push({FilePath:p.file,FunctionName:p.name,status:'SetupFailure',error:String(e)});}
}
const out=path.join(root,'results/task3_v2/targeted_validation.json');fs.mkdirSync(path.dirname(out),{recursive:true});fs.writeFileSync(out,JSON.stringify(results,null,2)+'\n');console.log(JSON.stringify(results,null,2));
