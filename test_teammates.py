import sqlite3
import unittest
import json
from unittest.mock import patch
import tracker

class Teammates(unittest.TestCase):
    @patch.object(tracker,'url',None)
    def test_side_and_withdrawal(self):
        with sqlite3.connect(':memory:') as c:
            c.execute('CREATE TABLE profiles(uid TEXT PRIMARY KEY,tag TEXT UNIQUE,data TEXT)')
            tracker.team_table(c)
            for who,side in [('me','red'),('ally','red'),('opponent','blue'),('private','red')]:
                stats=[] if who=='private' else [{}]
                c.execute('INSERT INTO profiles VALUES(?,?,?)',(who,who,json.dumps(dict(player=who+'#001',matches=stats))))
                c.execute('INSERT INTO shared_teams VALUES(?,?,?,0)',(who,'game',side))
            matches=[{}]
            tracker.attach_teammates(c,'me',matches)
            self.assertEqual(matches,[{'teammates':['ally#001']}])
            tracker.clear_teams(c,'ally')
            fresh=[{}]
            tracker.attach_teammates(c,'me',fresh)
            self.assertEqual(fresh,[{}])
