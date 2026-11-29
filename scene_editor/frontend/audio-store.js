/* Only generated audio is stored. Original footage stays in memory. */
(() => {
  let promise;
  function open(){return promise||(promise=new Promise((resolve,reject)=>{const request=indexedDB.open('scenesound-generated-audio',1);request.onupgradeneeded=()=>request.result.createObjectStore('takes');request.onsuccess=()=>resolve(request.result);request.onerror=()=>reject(request.error);}));}
  async function save(id,data){const db=await open();return new Promise((resolve,reject)=>{const tx=db.transaction('takes','readwrite');tx.objectStore('takes').put(data,id);tx.oncomplete=()=>resolve();tx.onerror=()=>reject(tx.error);tx.onabort=()=>reject(tx.error);});}
  async function load(id){const db=await open();return new Promise((resolve,reject)=>{const request=db.transaction('takes').objectStore('takes').get(id);request.onsuccess=()=>resolve(request.result);request.onerror=()=>reject(request.error);});}
  window.SceneSoundAudioStore={save,load};
})();
