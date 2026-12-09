import postStyle from "./ListPost/ListPost.module.css";

export function Skeleton({ kind, label, className = "", children }) {
  return (
    <div className={`skeleton ${className}`} data-skeleton={kind} role="status">
      <span className="sr-only">{label}</span>
      {children}
    </div>
  );
}

export function PostSkeleton({ count = 3, label = "Loading posts", className }) {
  return (
    <Skeleton kind="post" label={label} className={className}>
      {Array.from({ length: count }, (_, index) => (
        <div className={postStyle.box} aria-hidden="true" key={index}>
          <div className={postStyle.header_post}>
            <span className="skeleton-block size-[50px] shrink-0 rounded-full" />
            <div className="flex w-full min-w-0 items-center gap-2">
              <span className="skeleton-block h-3 w-24" />
              <span className="skeleton-block h-2.5 w-12" />
            </div>
          </div>
          <div className={postStyle["desc-box"]}>
            <span className="skeleton-block h-3 w-11/12" />
            <span className="skeleton-block mt-2 h-3 w-2/3" />
          </div>
          <div className={postStyle["status-bar"]}>
            <span className="skeleton-block h-[30px] w-10" />
            <span className="skeleton-block h-[30px] w-10" />
            <span className="skeleton-block h-[30px] w-10" />
          </div>
        </div>
      ))}
    </Skeleton>
  );
}

export function ProfileSkeleton({ className, avatarClassName }) {
  return (
    <Skeleton kind="profile" label="Loading profile" className={className}>
      <span className={`skeleton-block ${avatarClassName}`} aria-hidden="true" />
      <div className="w-full min-w-0 max-w-56" aria-hidden="true">
        <span className="skeleton-block h-6 w-4/5" />
        <span className="skeleton-block mt-2 h-3 w-1/2" />
        <span className="skeleton-block mt-3 h-3 w-1/3" />
      </div>
    </Skeleton>
  );
}
