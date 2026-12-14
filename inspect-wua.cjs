const fs=require('node:fs'),z=require('node:zlib'),crypto=require('node:crypto');
if(process.argv.length!==3) throw Error('Usage: node inspect-wua.cjs /path/to/file.wua');
const fd=fs.openSync(process.argv[2],'r'), size=fs.fstatSync(fd).size;
function read(o,n){if(!Number.isSafeInteger(o)||!Number.isSafeInteger(n)||o<0||n<0||o+n>size||n>134217728)throw Error('range');const b=Buffer.alloc(n);if(fs.readSync(fd,b,0,n,o)!==n)throw Error('short');return b}
const f=read(size-144,144), u=(b,i)=>Number(b.readBigUInt64BE(i));if(f.readUInt32BE(140)!==0x169f52d6||f.readUInt32BE(136)!==0x61bf3a01||u(f,128)!==size)throw Error('footer');
const sec=(i)=>read(u(f,i),u(f,i+8)),names=sec(32),tree=sec(48),off=sec(16),dataSize=u(f,8);
function kids(i){const start=tree.readUInt32BE(i*16+4), count=tree.readUInt32BE(i*16+8);if(start+count>tree.length/16)throw Error('tree');return Array.from({length:count},(_,j)=>{let id=start+j, v=tree.readUInt32BE(id*16), p=v&0x7fffffff,l=names[p++];if(l&128)l=(l&127)|(names[p++]<<7);return {id,name:names.toString('utf8',p,p+l),file:v>=0x80000000}})}
const root=kids(0); if(root.length!==1||root[0].file) throw Error('Expected one title directory in this build');console.log('ROOT',JSON.stringify(root));
function readNode(n){if(!n||!n.file)throw Error('file');let i=n.id*16,hi=tree.readUInt32BE(i+12),pos=tree.readUInt32BE(i+4)+(hi&65535)*2**32,len=tree.readUInt32BE(i+8)+(hi>>>16)*2**32;if(len>134217728)throw Error('node too large: '+len);let out=Buffer.alloc(len),w=0;while(w<len){let bi=Math.floor(pos/65536), ri=Math.floor(bi/16)*40, sub=bi%16, p=u(off,ri);for(let j=0;j<sub;j++)p+=off.readUInt16BE(ri+8+2*j)+1;let l=off.readUInt16BE(ri+8+2*sub)+1;if(p+l>dataSize)throw Error('block range');let b=read(u(f,0)+p,l);if(l!==65536)b=z.zstdDecompressSync(b,{maxOutputLength:65536});if(b.length!==65536)throw Error('block length');let bp=pos%65536,n=Math.min(len-w,65536-bp);b.copy(out,w,bp,bp+n);w+=n;pos+=n}return out}
const dirs=kids(root[0].id), get=(d,n)=>readNode(kids(dirs.find(x=>x.name===d).id).find(x=>x.name===n));
for(const [d,n] of [['code','app.xml'],['meta','meta.xml'],['code','cos.xml']]){let x=get(d,n).toString();console.log(n,JSON.stringify(Object.fromEntries([...x.matchAll(/<(title_id|title_version|product_code|region|longname_en|longname_fr|argstr|os_version|sdk_version|app_type)(?:\s[^>]*)?>([^<]*)<\//g)].map(m=>[m[1],m[2]]))))}
const b=get('code','Tekken.rpx'); if(b.subarray(0,6).toString('hex')!=='7f454c460102')throw Error('Not ELF32 BE');let p=b.readUInt32BE(32), es=b.readUInt16BE(46), n=b.readUInt16BE(48), si=b.readUInt16BE(50);if(es<40||si>=n||p+es*n>b.length)throw Error('ELF section table');const rows=Array.from({length:n},(_,i)=>{let k=p+es*i;return Array.from({length:10},(_,j)=>b.readUInt32BE(k+4*j))});function contents(row){const [,,, ,o,l]=row;if(o+l>b.length)throw Error('section range');let x=b.subarray(o,o+l);if(row[2]&0x08000000){const len=x.readUInt32BE(0);if(len>134217728)throw Error('section too large');x=z.inflateSync(x.subarray(4),{maxOutputLength:len});if(x.length!==len)throw Error('section size')}return x}
const strings=contents(rows[si]);function name(i){let end=strings.indexOf(0,i);if(end<0||i>=strings.length)throw Error('name');return strings.toString('ascii',i,end)}
console.log('RPX',JSON.stringify({bytes:b.length,sha256:crypto.createHash('sha256').update(b).digest('hex'),type:b.readUInt16BE(16).toString(16),machine:b.readUInt16BE(18),entry:b.readUInt32BE(24).toString(16),sections:n,relocations:rows.filter(r=>r[1]===4).reduce((a,r)=>a+contents(r).length/(r[9]||12),0),text:rows.filter(r=>name(r[0])==='.text').map(r=>({address:r[3].toString(16),bytes:contents(r).length})),imports:rows.map(r=>name(r[0])).filter(n=>/^\.[fd]import_/.test(n)),symbols:rows.filter(r=>r[1]===2).map(r=>contents(r).length/(r[9]||16))}));

// RPX matching the supported build only. Emit aggregate metadata, never game bytes.
const H=crypto.createHash('sha256').update(b).digest('hex');
if(H!=='fc0270465d384386f67804e48716e30bfbe85a5a1004e3a6bfe3ac75f9de5019')throw Error('Unsupported RPX hash');
const ti=rows.findIndex(r=>name(r[0])==='.text'), tx=contents(rows[ti]), va=rows[ti][3];
const expandedSize=(r)=>{
  if(!(r[2]&0x08000000))return r[5];
  if(r[4]+4>b.length||r[5]<4)throw Error('Invalid compressed section header');
  return b.readUInt32BE(r[4]);
};
const types={}, groups=[], marked=new Uint8Array(Math.ceil(tx.length/4));
for(const [si,r] of rows.entries()){
 if(r[1]!==4)continue;const x=contents(r),sz=r[9]||12;
 if(sz!==12||x.length%sz||!rows[r[7]])throw Error('Unexpected RELA layout');
 const target=rows[r[7]], targetSize=expandedSize(target), linked=rows[r[6]], counts={};
 if(!linked||linked[1]!==2)throw Error('RELA does not link a symbol table');
 const linkedCount=expandedSize(linked)/(linked[9]||16);
 if(!Number.isInteger(linkedCount))throw Error('Misaligned linked symbol table');let virtual=0,relativeOnly=0,other=0;
 for(let p=0;p<x.length;p+=sz){
   let off=x.readUInt32BE(p),info=x.readUInt32BE(p+4),type=info&255;
   if((info>>>8)>=linkedCount)throw Error('Relocation has invalid symbol index');
   types[type]=(types[type]||0)+1;counts[type]=(counts[type]||0)+1;
   let d;
   const abs=off>=target[3]&&off-target[3]<targetSize;
   // For compressed targets, sh_size refers to the stored size. Use expanded text extent for .text.
   if(r[7]===ti){
     if(off>=va&&off-va<tx.length){d=off-va;virtual++}
     else if(off<tx.length){d=off;relativeOnly++}
     else other++;
     if(d!==undefined)marked[d>>>2]=1;
   } else if(abs)virtual++; else if(off<targetSize)relativeOnly++; else other++;
 }
 groups.push({section:name(r[0]),target:name(target[0]),entries:x.length/sz,counts,virtual,relativeOnly,other});
}
if(groups.some(g=>g.relativeOnly||g.other))throw Error('Some relocations do not use the expected virtual address range');
const symRow=rows.find(r=>r[1]===2),sym=contents(symRow), stride=symRow[9]||16;
if(stride!==16||sym.length%16)throw Error('Unexpected symbol layout');
let eligible=0,picks=[],seen=new Set();
for(let p=0;p<sym.length;p+=stride) {
 let at=sym.readUInt32BE(p+4), l=sym.readUInt32BE(p+8), f=sym[p+12],t=sym.readUInt16BE(p+14);
 if(t!==ti||(f&15)!==2||at<va||l<8||l>24||l%4||(at-va)%4||at-va+l>tx.length||seen.has(at))continue;
 seen.add(at);let d=at-va, words=Array.from({length:l/4},(_,j)=>tx.readUInt32BE(d+4*j));
 if(marked.subarray(d>>>2,(d+l)>>>2).some(Boolean)||words.at(-1)!==0x4e800020)continue;
 let reg=new Set([3]),ops=[],valid=true;
 for(let w of words.slice(0,-1)){let op=w>>>26, rd=(w>>>21)&31,a=(w>>>16)&31,b=(w>>>11)&31;
  if(op===14&&(!a||reg.has(a))){ops.push('addi');reg.add(rd)}
  else if((w&0xfc0007ff)===0x7c000214&&reg.has(a)&&reg.has(b)){ops.push('add');reg.add(rd)}
  else if(op===24&&reg.has(rd)){ops.push('ori');reg.add(a)}
  else {valid=false;break}
 }
 if(!valid || !words.slice(0,-1).some(w=>((w>>>26)===24 ? (w>>>16)&31 : (w>>>21)&31)===3))continue;
 eligible++;
 if(picks.length<8 && words.slice(0,-1).some(w=>(w>>>26)===14 && ((w>>>16)&31)===3)){
    picks.push({at:at.toString(16),l,ops});
 }
}
console.log('MAP',JSON.stringify({types,groups,eligible,picks}));
fs.closeSync(fd);
