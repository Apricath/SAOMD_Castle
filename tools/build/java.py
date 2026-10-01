import subprocess,zipfile,json
from pathlib import Path
from tools.build.config import cfg, ROOT
HERE=cfg.java_output
stub=HERE/'java-stub/org/cocos2dx/cpp/AppActivity.java';stub.parent.mkdir(parents=True,exist_ok=True)
stub.write_text('package org.cocos2dx.cpp; public class AppActivity extends android.app.Activity { public void onCreate(android.os.Bundle b) { super.onCreate(b); } }')
appstub=HERE/'java-stub/android/support/multidex/MultiDexApplication.java';appstub.parent.mkdir(parents=True,exist_ok=True)
appstub.write_text('package android.support.multidex; public class MultiDexApplication extends android.app.Application {}')
classes=HERE/'java-classes';classes.mkdir(exist_ok=True)
android=str(cfg.android_jar)
subprocess.run([str(cfg.javac),'-encoding','UTF-8','-source','8','-target','8','-classpath',android,'-d',str(classes),str(stub),str(appstub),*map(str,(ROOT/'src/java/org/cocos2dx/cpp').glob('*.java'))],check=True)
jar=HERE/'diagnostics.jar'
with zipfile.ZipFile(jar,'w') as z:
 for p in classes.rglob('*.class'):
  if p.name not in ('AppActivity.class','MultiDexApplication.class'):z.write(p,p.relative_to(classes).as_posix())
out=HERE/'dex';out.mkdir(exist_ok=True)
subprocess.run([str(cfg.java),'-cp',str(cfg.build_tools/'lib/d8.jar'),'com.android.tools.r8.D8','--min-api','21','--lib',android,'--classpath',str(classes),'--output',str(out),str(jar)],check=True)
print('Diagnostics secondary dex ready')
