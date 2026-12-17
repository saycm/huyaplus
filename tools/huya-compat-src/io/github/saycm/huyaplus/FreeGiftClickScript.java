package io.github.saycm.huyaplus;

/** Uses the page's normal click handlers, scoped to the four-step free-gift card. */
final class FreeGiftClickScript {
    static final String STEP =
            "function(stage,probeOnly){"
            + "if(location.origin!=='https://hd.huya.com'||!/^\\/h5\\/welfare_center\\/(index|free_gift_daily)\\.html$/.test(location.pathname))return 'leave';"
            + "if(document.visibilityState!=='visible')return 'hidden';"
            + "function text(n){return(n.textContent||'').replace(/\\s/g,'');}"
            + "function steps(root){return Array.from(root.querySelectorAll('div,span,button,a')).filter(function(n){"
            + "return /^(?:看)?第[1-4]个(?:点击去看|就差一步|已观看|已完成|已领取)?$/.test(text(n));});}"
            + "var root=null;"
            + "if(/free_gift_daily\\.html$/.test(location.pathname))root=document.querySelector('.free-gift-daily');"
            + "else{var headings=document.querySelectorAll('h1,h2,h3,h4,div,span');"
            + "for(var i=0;i<headings.length&&!root;i++){"
            + "if(!/^(?:福利来袭[！!]?|惊喜来袭[！!]?)?每日免费领礼物$/.test(text(headings[i])))continue;"
            + "var parent=headings[i].parentElement;"
            + "for(var d=0;parent&&d<5;d++,parent=parent.parentElement){"
            + "var found=steps(parent);if([1,2,3,4].every(function(k){return found.some(function(n){return new RegExp('^(?:看)?第'+k+'个').test(text(n));});})){root=parent;break;}"
            + "}}}"
            + "if(!root)return 'wait:activity-root';"
            + "var schedule=root.querySelectorAll('.schedule__label');"
            + "var candidates=steps(root).filter(function(n){return new RegExp('^(?:看)?第'+(stage+1)+'个').test(text(n));});"
            + "var node=schedule.length===4?schedule[stage]:candidates[candidates.length-1];"
            + "if(!node)return 'wait:stage-count='+schedule.length;"
            + "var button=node.closest('button,a,[role=button],.schedule__label')||node;"
            + "if(/schedule__label--acquired|(?:^|[ _-])(?:received|completed)(?:$|[ _-])/.test(button.className||'')||/已观看|已完成|已领取/.test(text(node)))return 'done';"
            + "if(/free_gift_daily\\.html$/.test(location.pathname)){"
            + "if(!/schedule__label--active/.test(node.className||''))return 'wait:stage-class='+node.className;"
            + "button=root.querySelector('.watch-btn');if(!button)return 'wait:watch-button';}"
            + "var rect=button.getBoundingClientRect(),style=getComputedStyle(button);"
            + "if(button.disabled||button.getAttribute('aria-disabled')==='true'||/disabled|locked/.test(button.className||'')||!rect.width||!rect.height||style.display==='none'||style.visibility==='hidden'||style.pointerEvents==='none')return 'wait';"
            + "if(probeOnly)return 'ready';button.click();return 'clicked';"
            + "}";
}
