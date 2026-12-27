using System;
using System.Collections.Generic;
using System.IO;

namespace SafeTriage {
    internal static class ArchiveTest {
        static int n;
        static object Call(Archive db,string op,string kind="history",long key=0,string body="安全 🔷 ' 测试",bool ok=true) {
            var j=Archive.Json();
            var msg=j.Serialize(new {id=++n,op=op,kind=kind,key=key,meta="摘要",body=body});
            var res=j.Deserialize<Dictionary<string,object>>(db.Dispatch(msg));
            if((bool)res["ok"]!=ok || (int)res["id"]!=n) throw new Exception("Unexpected reply for "+op);
            return ok?res["value"]:null;
        }
        public static void Verify(string file) {
            using(var db=new Archive(file)) {
                for(int i=1;i<=30;i++) if((int)Call(db,"add")!=i)throw new Exception("identity");
                Call(db,"add","batch",0,new string('测',900000));
                Call(db,"add","wrong",0,"data",false);
                Call(db,"bad","batch",0,"data",false);
                Call(db,"get","batch",1,"data",false);
            }
            using(var db=new Archive(file)) {
                if((string)Call(db,"get","history",1)!="安全 🔷 ' 测试")throw new Exception("unicode");
                if(((string)Call(db,"get","batch",31)).Length!=900000)throw new Exception("batch");
                if(((System.Collections.IList)Call(db,"list")).Count!=26 ||
                  ((System.Collections.IList)Call(db,"list","history",6)).Count!=5)throw new Exception("paging");
                if(!(bool)Call(db,"delete","history",1))throw new Exception("delete");
                Call(db,"get","history",1,"data",false);
            }
        }
#if PORTABLE_TEST
        public static void Main() {
            string file=Path.Combine(Path.GetTempPath(),Guid.NewGuid()+".sqlite");
            try {Verify(file);Console.WriteLine("SQLite bridge PASS: "+n+" messages, reopen, paging, Unicode, deletion, validation. Linux test excludes Windows DPAPI.");}
            finally {File.Delete(file);}
        }
#endif
    }
}
