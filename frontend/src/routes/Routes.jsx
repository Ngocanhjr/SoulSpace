import { lazy, useEffect } from "react";
import { Routes, Route, Navigate, useParams, useSearchParams } from "react-router-dom";
import { useAuth } from "../config/auth";
import HomePage from "../page/HomePage/HomePage.jsx";
import PostPage from "../page/PostPage/PostPage.jsx";
import PublicProfilePage from "../page/PublicProfilePage/PublicProfilePage.jsx";
import SignIn from "../page/SignInPage/SignIn.jsx";
import SignUp from "../page/SignUpPage/SignUp.jsx";
import PostDetailPage from "../page/PostDetailPage/PostDetailPage.jsx";
import GooglePage from "../page/SignInPage/GooglePage.jsx";
import {MODEL_MANAGEMENT_PATH} from "../config/pageAccess";
import {adminAppUrl} from "../config/appLinks";
import {loadSearchPage, loadUserPage} from "./modules";

const UserPage = lazy(loadUserPage);
const SearchPage = lazy(loadSearchPage);

function AdminRedirect() {
  const adminUrl = adminAppUrl("/models");
  useEffect(() => { window.location.replace(adminUrl); }, [adminUrl]);
  return <p role="status">Đang mở <a href={adminUrl}>Quản lý mô hình</a>…</p>;
}

function ProfileRoute() {
  const { userId } = useParams();
  const { user } = useAuth();
  const [params] = useSearchParams();

  if (user?.id === userId && params.get("preview") !== "public") {
    return <Navigate to="/user" replace />;
  }
  return <PublicProfilePage />;
}

export default function Router() {
  return (
    <Routes>
      <Route path="/" element={<HomePage />} />
      <Route path="/post" element={<PostPage />} />
      <Route path="/post/:postId" element={<PostDetailPage />} />
      <Route path="/search" element={<SearchPage />} />
      <Route path="/search/user/:userId" element={<ProfileRoute />} />
      <Route path="/search/post/:postId" element={<PostDetailPage />} />
      <Route path="/user" element={<UserPage />} />
      <Route path="/user/:userId" element={<ProfileRoute />} />
      <Route path="/signin" element={<SignIn />} />
      <Route path="/auth/google/:step" element={<GooglePage />} />
      <Route path="/signup" element={<SignUp />} />
      <Route path="/home" element={<HomePage />} />
      <Route path={MODEL_MANAGEMENT_PATH} element={<AdminRedirect />} />
    </Routes>
  );
}
