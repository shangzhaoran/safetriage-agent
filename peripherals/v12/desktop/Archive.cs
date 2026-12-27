using System;
using System.IO;
using System.Text;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Web.Script.Serialization;

namespace SafeTriage {
    internal sealed class Request {
        public int id {get;set;}
        public string op {get;set;}
        public string kind {get;set;}
        public long key {get;set;}
        public string meta {get;set;}
        public string body {get;set;}
    }

    // Immutable records. Paging reads at most 26 summaries, never dialogue bodies.
    internal sealed class Archive : IDisposable {
#if PORTABLE_TEST
        const string Lib="libsqlite3.so.0";
#else
        const string Lib="winsqlite3.dll";
#endif
        const CallingConvention CC=CallingConvention.Cdecl;
        [DllImport(Lib, CallingConvention=CC, ExactSpelling=true, CharSet=CharSet.Unicode)]
        static extern int sqlite3_open16(string file,out IntPtr db);
        [DllImport(Lib, CallingConvention=CC)] static extern int sqlite3_close(IntPtr db);
        [DllImport(Lib, CallingConvention=CC)] static extern int sqlite3_busy_timeout(IntPtr db,int ms);
        [DllImport(Lib, CallingConvention=CC, ExactSpelling=true, CharSet=CharSet.Unicode)]
        static extern int sqlite3_prepare16_v2(IntPtr db,string sql,int bytes,out IntPtr stmt,IntPtr tail);
        [DllImport(Lib, CallingConvention=CC)] static extern int sqlite3_finalize(IntPtr stmt);
        [DllImport(Lib, CallingConvention=CC)] static extern int sqlite3_step(IntPtr stmt);
        [DllImport(Lib, CallingConvention=CC)] static extern long sqlite3_last_insert_rowid(IntPtr db);
        [DllImport(Lib, CallingConvention=CC)] static extern int sqlite3_changes(IntPtr db);
        [DllImport(Lib, CallingConvention=CC, ExactSpelling=true,CharSet=CharSet.Unicode)]
        static extern int sqlite3_bind_text16(IntPtr stmt,int index,string text,int bytes,IntPtr free);
        [DllImport(Lib, CallingConvention=CC)] static extern IntPtr sqlite3_column_text16(IntPtr stmt,int col);
        [DllImport(Lib, CallingConvention=CC)] static extern long sqlite3_column_int64(IntPtr stmt,int col);
        IntPtr db;
        internal static JavaScriptSerializer Json() {
            return new JavaScriptSerializer{MaxJsonLength=16000000,RecursionLimit=16};
        }
        static void Check(int code) {
            if(code!=0)throw new IOException("SQLite error "+code);
        }
        public Archive(string file) {
            try {
                Check(sqlite3_open16(file,out db));
                Check(sqlite3_busy_timeout(db,3000));
                Execute("PRAGMA secure_delete=ON",null);
                Execute("CREATE TABLE IF NOT EXISTS records (id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL CHECK(kind IN ('history','batch')), meta TEXT NOT NULL, body TEXT NOT NULL)",null);
                Execute("CREATE INDEX IF NOT EXISTS records_kind ON records(kind,id DESC)",null);
            } catch { Dispose(); throw; }
        }
        public void Dispose() {
            if(db!=IntPtr.Zero){sqlite3_close(db);db=IntPtr.Zero;}
        }
        void Execute(string sql,Action<IntPtr> read,params string[] args) {
            IntPtr stmt;
            Check(sqlite3_prepare16_v2(db,sql,-1,out stmt,IntPtr.Zero));
            try {
                for(int i=0;i<args.Length;i++)
                    Check(sqlite3_bind_text16(stmt,i+1,args[i],-1,new IntPtr(-1)));
                int rc;
                while((rc=sqlite3_step(stmt))==100) if(read!=null)read(stmt);
                if(rc!=101)Check(rc);
            } finally {sqlite3_finalize(stmt);}
        }
        static string Seal(string s) {
            var data=Encoding.UTF8.GetBytes(s);
#if !PORTABLE_TEST
            data=ProtectedData.Protect(data,null,DataProtectionScope.CurrentUser);
#endif
            return Convert.ToBase64String(data);
        }
        static string Unseal(IntPtr row,int col) {
            var data=Convert.FromBase64String(Marshal.PtrToStringUni(sqlite3_column_text16(row,col)));
#if !PORTABLE_TEST
            data=ProtectedData.Unprotect(data,null,DataProtectionScope.CurrentUser);
#endif
            return Encoding.UTF8.GetString(data);
        }
        object Run(Request q) {
            if(q.id<=0 || (q.kind!="history" && q.kind!="batch") || q.key<0)
                throw new InvalidDataException();
            string id=q.key.ToString(System.Globalization.CultureInfo.InvariantCulture);
            switch(q.op) {
                case "list":
                    var summaries=new List<object>();
                    Execute("SELECT id,meta FROM records WHERE kind=? AND id<? ORDER BY id DESC LIMIT 26",
                        row=>summaries.Add(new {key=sqlite3_column_int64(row,0),meta=Unseal(row,1)}),
                        q.kind,q.key==0?"9223372036854775807":id);
                    return summaries;
                case "add":
                    if(String.IsNullOrEmpty(q.meta)||q.meta.Length>1024||String.IsNullOrEmpty(q.body)||q.body.Length>4000000)
                        throw new InvalidDataException();
                    Execute("INSERT INTO records(kind,meta,body) VALUES (?,?,?)",null,q.kind,Seal(q.meta),Seal(q.body));
                    return sqlite3_last_insert_rowid(db);
                case "get":
                    string body=null;
                    Execute("SELECT body FROM records WHERE kind=? AND id=?",
                        row=>body=Unseal(row,0),q.kind,id);
                    if(body==null)throw new InvalidDataException();
                    return body;
                case "delete":
                    Execute("DELETE FROM records WHERE kind=? AND id=?",null,q.kind,id);
                    return sqlite3_changes(db)==1;
                default: throw new InvalidDataException();
            }
        }
        public string Dispatch(string message) {
            var json=Json();
            int id=0;
            try {
                if(String.IsNullOrEmpty(message)||message.Length>16000000)throw new InvalidDataException();
                var q=json.Deserialize<Request>(message);
                id=q.id;
                var value=Run(q);
                return json.Serialize(new {id=id,ok=true,value=value});
            } catch {return json.Serialize(new {id=id,ok=false});}
        }
    }
}
