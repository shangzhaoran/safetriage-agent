// Compile only for Linux integration tests with PORTABLE_TEST.
using System;
using System.Text;
namespace SafeTriage {
    static class SQLiteLoop {
        public static void Main(string[] args) {
            Console.InputEncoding=new UTF8Encoding(false);
            Console.OutputEncoding=new UTF8Encoding(false);
            using(var db=new Archive(args[0])) {
                string row;
                while((row=Console.ReadLine())!=null)Console.WriteLine(db.Dispatch(row));
            }
        }
    }
}
